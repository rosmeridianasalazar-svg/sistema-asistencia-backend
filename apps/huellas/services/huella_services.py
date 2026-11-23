from contextlib import contextmanager

from django.db import connection, transaction
from django.core.exceptions import ValidationError

from apps.huellas.models import Huellas
from apps.huellas.selectors.huella_selectors import (
    obtener_id_sensor_disponible,
)


@contextmanager
def bloquear_dispositivo():
    connection.ensure_connection()

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_try_advisory_lock(%s, %s)",
            [2026, 608]
        )
        bloqueado = cursor.fetchone()[0]

    if not bloqueado:
        raise ValidationError(
            "El dispositivo está ejecutando otra operación."
        )

    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_unlock(%s, %s)",
                [2026, 608]
            )


def validar_respuesta_sensor(resultado, id_sensor, accion):
    if (
        not isinstance(resultado, dict)
        or resultado.get('exito') is not True
        or resultado.get('huella_id_sensor') != id_sensor
    ):
        mensaje = (
            resultado.get('mensaje')
            if isinstance(resultado, dict)
            else None
        )

        raise ValidationError(
            mensaje or f'El sensor no confirmó la operación: {accion}.'
        )


def validar_datos_huella(usuario, mano, dedo, id_excluir=None):

    if not usuario.estado:
        raise ValidationError("El usuario está inactivo.")

    if mano not in dict(Huellas.MANOS):
        raise ValidationError("La mano seleccionada no es válida.")

    if dedo not in dict(Huellas.DEDOS):
        raise ValidationError("El dedo seleccionado no es válido.")

    queryset = Huellas.objects.filter(
        usuarios_id_usuario=usuario,
        mano=mano,
        dedo=dedo,
        estado_huella=True
    )

    if id_excluir is not None:
        queryset = queryset.exclude(id_huella=id_excluir)

    if queryset.exists():
        raise ValidationError(
            "El usuario ya tiene registrada una huella de ese dedo."
        )


def obtener_nuevo_id_sensor():

    id_sensor = obtener_id_sensor_disponible()

    if id_sensor is None:
        raise ValidationError(
            "No hay identificadores disponibles entre 2 y 127."
        )

    return id_sensor


def registrar_huella(
    usuario,
    mano,
    dedo,
    registrar_en_sensor,
    eliminar_en_sensor
):
    with bloquear_dispositivo():

        validar_datos_huella(usuario, mano, dedo)

        id_sensor = obtener_nuevo_id_sensor()

        resultado = registrar_en_sensor(id_sensor)

        validar_respuesta_sensor(
            resultado,
            id_sensor,
            "registro"
        )

        try:
            with transaction.atomic():
                return Huellas.objects.create(
                    usuarios_id_usuario=usuario,
                    huella_id_sensor=id_sensor,
                    mano=mano,
                    dedo=dedo,
                    estado_huella=True
                )

        except Exception as error:
            eliminacion = eliminar_en_sensor(id_sensor)

            if (
                not isinstance(eliminacion, dict)
                or eliminacion.get('exito') is not True
            ):
                raise ValidationError(
                    "La huella se registró en el sensor, pero no pudo "
                    "guardarse en Supabase. Es necesario verificar "
                    "la sincronización."
                ) from error

            raise ValidationError(
                "No se pudo guardar la huella. Se eliminó del sensor."
            ) from error


def reemplazar_huella(
    id_huella,
    usuario,
    mano,
    dedo,
    registrar_en_sensor,
    eliminar_en_sensor
):
    with bloquear_dispositivo():

        anterior = (
            Huellas.objects
            .filter(
                id_huella=id_huella,
                estado_huella=True
            )
            .first()
        )

        if anterior is None:
            raise ValidationError(
                "La huella no existe o ya está desactivada."
            )

        validar_datos_huella(
            usuario,
            mano,
            dedo,
            id_excluir=id_huella
        )

        id_nuevo = obtener_nuevo_id_sensor()

        # Primero se registra la nueva huella físicamente.
        resultado = registrar_en_sensor(id_nuevo)

        validar_respuesta_sensor(
            resultado,
            id_nuevo,
            "registro de reemplazo"
        )

        # Se crea la nueva y se desactiva la anterior en una transacción.
        try:
            with transaction.atomic():

                nueva = Huellas.objects.create(
                    usuarios_id_usuario=usuario,
                    huella_id_sensor=id_nuevo,
                    mano=mano,
                    dedo=dedo,
                    estado_huella=True
                )

                actualizadas = Huellas.objects.filter(
                    id_huella=id_huella,
                    estado_huella=True
                ).update(estado_huella=False)

                if actualizadas != 1:
                    raise ValidationError(
                        "No se pudo actualizar la huella anterior."
                    )

        except Exception as error:

            eliminacion = eliminar_en_sensor(id_nuevo)

            if (
                not isinstance(eliminacion, dict)
                or eliminacion.get('exito') is not True
            ):
                raise ValidationError(
                    "No se pudo guardar el reemplazo y tampoco se pudo "
                    "retirar la nueva huella del sensor. Verifica "
                    "la sincronización."
                ) from error

            raise ValidationError(
                "No se pudo guardar el reemplazo. La nueva huella "
                "fue eliminada del sensor."
            ) from error

        # La nueva huella ya está guardada. Ahora retiramos la anterior.
        eliminacion_anterior = eliminar_en_sensor(
            anterior.huella_id_sensor
        )

        if (
            not isinstance(eliminacion_anterior, dict)
            or eliminacion_anterior.get('exito') is not True
        ):
            # Intentamos revertir el cambio en la base de datos.
            try:
                with transaction.atomic():

                    Huellas.objects.filter(
                        id_huella=nueva.id_huella
                    ).update(estado_huella=False)

                    Huellas.objects.filter(
                        id_huella=anterior.id_huella
                    ).update(estado_huella=True)

            except Exception as error:
                raise ValidationError(
                    "No se pudo eliminar la huella anterior y tampoco "
                    "se pudo revertir el cambio en Supabase. "
                    "Se requiere revisar la sincronización."
                ) from error

            # Intentamos retirar también la huella nueva.
            limpieza = eliminar_en_sensor(id_nuevo)

            if (
                not isinstance(limpieza, dict)
                or limpieza.get('exito') is not True
            ):
                raise ValidationError(
                    "No se pudo completar el reemplazo. Se reactivó "
                    "el registro anterior, pero no se pudo retirar "
                    "la nueva huella del sensor. Revisa la sincronización."
                )

            raise ValidationError(
                "No se pudo eliminar la huella anterior. "
                "Se revirtió el reemplazo."
            )

        return nueva


def desactivar_huella(id_huella, eliminar_en_sensor):

    with bloquear_dispositivo():

        huella = (
            Huellas.objects
            .filter(
                id_huella=id_huella,
                estado_huella=True
            )
            .first()
        )

        if huella is None:
            raise ValidationError(
                "La huella no existe o ya está desactivada."
            )

        resultado = eliminar_en_sensor(
            huella.huella_id_sensor
        )

        validar_respuesta_sensor(
            resultado,
            huella.huella_id_sensor,
            "eliminación"
        )

        try:
            with transaction.atomic():

                actualizadas = Huellas.objects.filter(
                    id_huella=id_huella,
                    estado_huella=True
                ).update(estado_huella=False)

                if actualizadas != 1:
                    raise ValidationError(
                        "No se pudo actualizar el estado de la huella."
                    )

            huella.estado_huella = False
            return huella

        except Exception as error:
            raise ValidationError(
                "El sensor eliminó la huella, pero no se pudo actualizar "
                "su estado en Supabase. Verifica la sincronización."
            ) from error