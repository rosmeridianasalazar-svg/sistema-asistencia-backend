from contextlib import contextmanager

from django.db import connection, transaction, IntegrityError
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


def registrar_huella(usuario, mano, dedo, registrar_en_sensor,
                     eliminar_en_sensor):
    if not usuario.estado:
        raise ValidationError("El usuario está inactivo.")

    if mano not in dict(Huellas.MANOS):
        raise ValidationError("La mano seleccionada no es válida.")

    if dedo not in dict(Huellas.DEDOS):
        raise ValidationError("El dedo seleccionado no es válido.")

    with bloquear_dispositivo():
        if Huellas.objects.filter(
            usuarios_id_usuario=usuario,
            mano=mano,
            dedo=dedo,
            estado_huella=True
        ).exists():
            raise ValidationError(
                "El usuario ya tiene registrada una huella de ese dedo."
            )

        id_sensor = obtener_id_sensor_disponible()

        if id_sensor is None:
            raise ValidationError(
                "No hay identificadores disponibles entre 1 y 127."
            )

        resultado = registrar_en_sensor(id_sensor)

        if (
            not isinstance(resultado, dict)
            or resultado.get("exito") is not True
            or resultado.get("huella_id_sensor") != id_sensor
        ):
            mensaje = (
                resultado.get("mensaje")
                if isinstance(resultado, dict) else None
            )
            raise ValidationError(
                mensaje or "El sensor no confirmó el registro."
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
                or eliminacion.get("exito") is not True
            ):
                raise ValidationError(
                    "La huella se registró en el sensor, pero no pudo "
                    "guardarse en Supabase. Se requiere verificar la "
                    "sincronización del dispositivo."
                ) from error

            raise ValidationError(
                "No se pudo guardar la huella. Se eliminó del sensor."
            ) from error


def desactivar_huella(id_huella, eliminar_en_sensor):
    with bloquear_dispositivo():
        huella = Huellas.objects.filter(
            id_huella=id_huella,
            estado_huella=True
        ).first()

        if huella is None:
            raise ValidationError(
                "La huella no existe o ya está desactivada."
            )

        resultado = eliminar_en_sensor(huella.huella_id_sensor)

        if (
            not isinstance(resultado, dict)
            or resultado.get("exito") is not True
        ):
            mensaje = (
                resultado.get("mensaje")
                if isinstance(resultado, dict) else None
            )
            raise ValidationError(
                mensaje or "El sensor no confirmó la eliminación."
            )

        try:
            with transaction.atomic():
                actualizadas = Huellas.objects.filter(
                    id_huella=id_huella,
                    estado_huella=True
                ).update(estado_huella=False)

            if actualizadas != 1:
                raise ValidationError(
                    "El sensor eliminó la huella, pero no se pudo "
                    "actualizar su estado en Supabase. Verifica la "
                    "sincronización."
                )

            huella.estado_huella = False
            return huella

        except ValidationError:
            raise
        except Exception as error:
            raise ValidationError(
                "El sensor eliminó la huella, pero ocurrió un error "
                "al actualizar Supabase. Verifica la sincronización."
            ) from error