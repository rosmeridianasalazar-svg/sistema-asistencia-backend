from apps.dispositivo.services.mqtt_service import enviar_orden


def _ejecutar_orden(tipo_orden, id_sensor):
    try:
        respuesta = enviar_orden(
            tipo_orden=tipo_orden,
            id_sensor=id_sensor
        )

        if respuesta.get("tipo_orden") != tipo_orden:
            return {
                "exito": False,
                "mensaje": "La respuesta no corresponde a la orden enviada."
            }

        if respuesta.get("huella_id_sensor") != id_sensor:
            return {
                "exito": False,
                "mensaje": "El ID confirmado no coincide con el solicitado."
            }

        return {
            "exito": respuesta.get("exito") is True,
            "huella_id_sensor": id_sensor,
            "mensaje": respuesta.get(
                "mensaje",
                "El dispositivo no proporcionó un mensaje."
            )
        }

    except TimeoutError:
        return {
            "exito": False,
            "mensaje": "El dispositivo no respondió dentro del tiempo permitido."
        }

    except ConnectionError:
        return {
            "exito": False,
            "mensaje": "No se pudo establecer comunicación con el dispositivo."
        }

    except RuntimeError:
        return {
            "exito": False,
            "mensaje": "El dispositivo no está disponible para procesar la operación."
        }


def registrar_huella_en_dispositivo(id_sensor):
    return _ejecutar_orden(
        tipo_orden="REGISTRAR_HUELLA",
        id_sensor=id_sensor
    )


def eliminar_huella_en_dispositivo(id_sensor):
    return _ejecutar_orden(
        tipo_orden="ELIMINAR_HUELLA",
        id_sensor=id_sensor
    )