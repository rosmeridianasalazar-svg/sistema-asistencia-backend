import os
import ssl
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

cliente = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id='django-prueba'
)

cliente.username_pw_set(
    os.getenv('MQTT_USERNAME'),
    os.getenv('MQTT_PASSWORD')
)

cliente.tls_set(
    ca_certs=os.getenv('MQTT_CA_CERT'),
    cert_reqs=ssl.CERT_REQUIRED,
    tls_version=ssl.PROTOCOL_TLS_CLIENT
)

try:
    cliente.connect(
        os.getenv('MQTT_HOST'),
        int(os.getenv('MQTT_PORT', 8883)),
        60
    )

    cliente.loop_start()

    resultado = cliente.publish(
        'asistencia/prueba',
        'Django conectado correctamente',
        qos=1
    )

    resultado.wait_for_publish(timeout=10)

    if not resultado.is_published():
        raise RuntimeError('No se confirmó la publicación MQTT.')

    print('CONEXIÓN MQTT EXITOSA')

finally:
    cliente.loop_stop()
    cliente.disconnect()