from django.conf import settings
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import PermissionDenied

from apps.usuarios.models import Usuarios
from apps.huellas.models import Huellas
from apps.asistencias.models import Asistencias
from apps.horarios.models import AsignacionHorario, AsignacionDias
from apps.sustentaciones.models import Sustentaciones
from apps.notificaciones.services.models import Notificaciones

from apps.huellas.services.huella_services import (
    bloquear_dispositivo,
    validar_respuesta_sensor,
)

from apps.respaldos.services.respaldo_service import (
    generar_hash_respaldo
)


# def eliminar_usuario_completo(
#     id_usuario,
#     hash_esperado,
#     eliminar_en_sensor
# ):
#     protegido_id = getattr(
#         settings,
#         'RESPALDO_ADMIN_PROTEGIDO_ID',
#         1
#     )

#     if id_usuario == protegido_id:
#         raise PermissionDenied(
#             'No se puede eliminar al administrador principal.'
#         )

#     usuario = Usuarios.objects.filter(
#         id_usuario=id_usuario
#     ).first()

#     if not usuario:
#         return False

#     # Comprobar integridad del respaldo.
#     hash_actual = generar_hash_respaldo(id_usuario)

#     if not hash_actual or hash_actual != hash_esperado:
#         return None

#     # Bloquear el dispositivo durante toda la operación.
#     with bloquear_dispositivo():

#         huellas = list(
#             Huellas.objects.filter(
#                 usuarios_id_usuario_id=id_usuario,
#                 estado_huella=True
#             ).order_by('id_huella')
#         )

#         # Eliminar y verificar cada huella en el sensor.
#         for huella in huellas:

#             try:
#                 resultado = eliminar_en_sensor(
#                     huella.huella_id_sensor
#                 )

#                 validar_respuesta_sensor(
#                     resultado,
#                     huella.huella_id_sensor,
#                     'eliminación'
#                 )

#             except Exception as error:
#                 raise DjangoValidationError(
#                     f'No se pudo eliminar la huella '
#                     f'{huella.id_huella} (sensor '
#                     f'{huella.huella_id_sensor}). '
#                     f'No se eliminaron los registros del usuario. '
#                     f'Detalle: {error}'
#                 ) from error

#         # Eliminar registros únicamente después de confirmar
#         # todas las eliminaciones físicas.
#         with transaction.atomic():

#             usuario = Usuarios.objects.select_for_update().filter(
#                 id_usuario=id_usuario
#             ).first()

#             if not usuario:
#                 return False

#             # Comprobar nuevamente que los datos no cambiaron.
#             hash_actual = generar_hash_respaldo(id_usuario)

#             if not hash_actual or hash_actual != hash_esperado:
#                 raise DjangoValidationError(
#                     'Los datos cambiaron durante la eliminación. '
#                     'Se conservaron los registros del usuario.'
#                 )

#             Sustentaciones.objects.filter(
#                 usuarios_id_usuario_id=id_usuario
#             ).delete()

#             Notificaciones.objects.filter(
#                 usuarios_id_usuario_id=id_usuario
#             ).delete()

#             asignaciones = AsignacionHorario.objects.filter(
#                 usuarios_id_usuario_id=id_usuario
#             )

#             ids = list(
#                 asignaciones.values_list(
#                     'id_asignacion',
#                     flat=True
#                 )
#             )

#             AsignacionDias.objects.filter(
#                 asignacion_horario_id_asignacion_id__in=ids
#             ).delete()

#             asignaciones.delete()

#             Asistencias.objects.filter(
#                 huellas_id_huella__usuarios_id_usuario_id=id_usuario
#             ).delete()

#             Huellas.objects.filter(
#                 usuarios_id_usuario_id=id_usuario
#             ).delete()

#             usuario.delete()

#     return True

def eliminar_usuario_completo(
    id_usuario, hash_esperado, eliminar_en_sensor
):
    protegido_id = getattr(settings, 'RESPALDO_ADMIN_PROTEGIDO_ID', 1)

    if id_usuario == protegido_id:
        raise PermissionDenied(
            'No se puede eliminar al administrador principal.'
        )

    usuario = Usuarios.objects.filter(id_usuario=id_usuario).first()

    if not usuario:
        return False

    # Comprobar integridad del respaldo solo si se requiere respaldo (tiene asistencias).
    if hash_esperado is not None:
        hash_actual = generar_hash_respaldo(id_usuario)
        if not hash_actual or hash_actual != hash_esperado:
            return None

    # Bloquear el dispositivo durante toda la operación.
    with bloquear_dispositivo():

        huellas = list(
            Huellas.objects.filter(
                usuarios_id_usuario_id=id_usuario, estado_huella=True
            ).order_by('id_huella')
        )

        # Eliminar y verificar cada huella en el sensor.
        for huella in huellas:

            try:
                resultado = eliminar_en_sensor(huella.huella_id_sensor)

                validar_respuesta_sensor(
                    resultado, huella.huella_id_sensor, 'eliminación'
                )

            # except Exception as error:
            #     raise DjangoValidationError(
            #         f'No se pudo eliminar la huella '
            #         f'{huella.id_huella} (sensor '
            #         f'{huella.huella_id_sensor}). '
            #         f'No se eliminaron los registros del usuario. '
            #         f'Detalle: {error}'
            #     ) from error
                
            except Exception as error:
                # Extrae el texto limpio sin corchetes ni comillas si viene de un ValidationError
                detalle = error.messages[0] if hasattr(error, 'messages') and error.messages else str(error)

                raise DjangoValidationError(
                    f'No se pudo eliminar la huella #{huella.id_huella} del sensor (ID {huella.huella_id_sensor}): '
                    f'{detalle.lower()} Por seguridad, no se borró ningún dato del usuario. '
                    f'Verifica la conexión del dispositivo e inténtalo de nuevo.'
                ) from error


        # Eliminar registros únicamente después de confirmar
        # todas las eliminaciones físicas.
        with transaction.atomic():

            usuario = (
                Usuarios.objects.select_for_update()
                .filter(id_usuario=id_usuario)
                .first()
            )

            if not usuario:
                return False

            # Comprobar nuevamente dentro de la transacción.
            if hash_esperado is not None:
                hash_actual = generar_hash_respaldo(id_usuario)
                if not hash_actual or hash_actual != hash_esperado:
                    raise DjangoValidationError(
                        'Los datos cambiaron durante la eliminación. '
                        'Se conservaron los registros del usuario.'
                    )
            else:
                # Si no se exigió respaldo, asegurar que no registró asistencias recién.
                if Asistencias.objects.filter(
                    huellas_id_huella__usuarios_id_usuario_id=id_usuario
                ).exists():
                    raise DjangoValidationError(
                        'El usuario registró asistencias recientemente. '
                        'Debes descargar un respaldo antes de eliminarlo.'
                    )

            Sustentaciones.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).delete()

            Notificaciones.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).delete()

            asignaciones = AsignacionHorario.objects.filter(
                usuarios_id_usuario_id=id_usuario
            )

            ids = list(asignaciones.values_list('id_asignacion', flat=True))

            AsignacionDias.objects.filter(
                asignacion_horario_id_asignacion_id__in=ids
            ).delete()

            asignaciones.delete()

            Asistencias.objects.filter(
                huellas_id_huella__usuarios_id_usuario_id=id_usuario
            ).delete()

            Huellas.objects.filter(usuarios_id_usuario_id=id_usuario).delete()

            usuario.delete()

    return True