import json
import ssl
import threading
from uuid import uuid4

import paho.mqtt.client as mqtt
from django.conf import settings


_cliente = None

_bloqueo = threading.Lock()
_bloqueo_orden = threading.Lock()

_conectado = threading.Event()

_pendientes = {}
_pendientes_lock = threading.Lock()


# RECEPCION DE RESPUESTAS
def _recibir_mensaje(cliente, userdata, mensaje):
    try:
        respuesta = json.loads(mensaje.payload.decode("utf-8"))

        if not isinstance(respuesta, dict):
            return

        command_id = respuesta.get("command_id")

        if not command_id:
            return

        with _pendientes_lock:
            pendiente = _pendientes.get(command_id)

            if pendiente:
                pendiente["respuesta"] = respuesta
                pendiente["evento"].set()

    except (ValueError, UnicodeDecodeError):
        return

# CONEXION MQTT
def _al_conectar(cliente, userdata, flags, reason_code, properties):
    if reason_code != 0:
        return

    dispositivo = settings.MQTT_DEVICE_ID

    resultado, _ = cliente.subscribe(
        f"asistencia/{dispositivo}/respuestas",
        qos=1
    )

    if resultado == mqtt.MQTT_ERR_SUCCESS:
        _conectado.set()


def _al_desconectar(
    cliente,
    userdata,
    disconnect_flags,
    reason_code,
    properties
):
    _conectado.clear()

    with _pendientes_lock:
        for pendiente in _pendientes.values():
            pendiente["error"] = "Se perdió la conexión MQTT."
            pendiente["evento"].set()


# OBTENER CLIENTE MQTT
def obtener_cliente():
    global _cliente

    with _bloqueo:

        if _cliente and _cliente.is_connected():
            return _cliente

        # Limpiar una conexión anterior que ya no funciona.
        if _cliente:
            _cliente.loop_stop()
            _cliente.disconnect()
            _cliente = None

        _conectado.clear()

        cliente = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"django-{uuid4().hex[:12]}"
        )

        cliente.username_pw_set(
            settings.MQTT_USERNAME,
            settings.MQTT_PASSWORD
        )

        cliente.tls_set(
            ca_certs=str(settings.MQTT_CA_CERT),
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT
        )

        cliente.on_connect = _al_conectar
        cliente.on_message = _recibir_mensaje
        cliente.on_disconnect = _al_desconectar

        try:
            cliente.connect(
                settings.MQTT_HOST,
                settings.MQTT_PORT,
                keepalive=60
            )

            cliente.loop_start()

            if not _conectado.wait(timeout=10):
                raise ConnectionError(
                    "No se pudo establecer la conexión MQTT "
                    "o suscribirse al canal de respuestas."
                )

            if not cliente.is_connected():
                raise ConnectionError(
                    "La conexión MQTT se perdió durante la inicialización."
                )

            _cliente = cliente
            return _cliente

        except Exception:
            cliente.loop_stop()
            cliente.disconnect()
            raise

# ENVIAR ORDEN Y ESPERAR RESPUESTA
def enviar_orden(
    tipo_orden,
    id_sensor,
    datos=None,
    timeout=90
):
    if not _bloqueo_orden.acquire(timeout=5):
        raise RuntimeError(
            "El dispositivo está ejecutando otra operación."
        )

    command_id = str(uuid4())
    evento = threading.Event()

    pendiente = {
        "evento": evento,
        "respuesta": None,
        "error": None
    }

    try:
        cliente = obtener_cliente()

        dispositivo = settings.MQTT_DEVICE_ID

        orden = {
            "command_id": command_id,
            "tipo_orden": tipo_orden,
            "huella_id_sensor": id_sensor,
            "datos": datos or {}
        }

        with _pendientes_lock:
            _pendientes[command_id] = pendiente

        resultado = cliente.publish(
            f"asistencia/{dispositivo}/ordenes",
            json.dumps(orden),
            qos=1
        )

        if resultado.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError(
                "No se pudo publicar la orden MQTT."
            )

        try:
            resultado.wait_for_publish(timeout=10)
        except RuntimeError as error:
            raise ConnectionError(
                "Tiempo agotado al publicar la orden MQTT."
            ) from error

        if not resultado.is_published():
            raise ConnectionError(
                "La orden no pudo confirmarse en el broker MQTT."
            )

        if not evento.wait(timeout=timeout):
            raise TimeoutError(
                "El ESP32 no respondió dentro del tiempo establecido."
            )

        if pendiente["error"]:
            raise ConnectionError(pendiente["error"])

        respuesta = pendiente["respuesta"]

        if not isinstance(respuesta, dict):
            raise ConnectionError(
                "El ESP32 devolvió una respuesta inválida."
            )

        return respuesta

    finally:
        with _pendientes_lock:
            _pendientes.pop(command_id, None)

        _bloqueo_orden.release()

# CERRAR CONEXION
def cerrar_cliente():
    global _cliente

    with _bloqueo:
        if _cliente:
            _cliente.disconnect()
            _cliente.loop_stop()
            _cliente = None

        _conectado.clear()