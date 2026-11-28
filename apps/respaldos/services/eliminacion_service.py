from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from apps.usuarios.models import Usuarios
from apps.huellas.models import Huellas
from apps.asistencias.models import Asistencias
from apps.horarios.models import AsignacionHorario, AsignacionDias
from apps.sustentaciones.models import Sustentaciones
from apps.notificaciones.services.models import Notificaciones

from apps.respaldos.services.respaldo_service import generar_hash_respaldo


@transaction.atomic
def eliminar_usuario_completo(id_usuario, hash_esperado):

    protegido_id = settings.RESPALDO_ADMIN_PROTEGIDO_ID

    if id_usuario == protegido_id:
        raise PermissionDenied(
            'No se puede eliminar al administrador principal.'
        )

    usuario = Usuarios.objects.select_for_update().filter(
        id_usuario=id_usuario
    ).first()

    if not usuario:
        return False

    hash_actual = generar_hash_respaldo(id_usuario)

    if hash_actual != hash_esperado:
        return None

    # Sustentaciones y notificaciones.
    Sustentaciones.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).delete()

    Notificaciones.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).delete()

    # Días y asignaciones de horarios.
    asignaciones = AsignacionHorario.objects.filter(
        usuarios_id_usuario_id=id_usuario
    )

    ids_asignaciones = list(
        asignaciones.values_list('id_asignacion', flat=True)
    )

    AsignacionDias.objects.filter(
        asignacion_horario_id_asignacion_id__in=ids_asignaciones
    ).delete()

    asignaciones.delete()

    # Asistencias vinculadas a las huellas del usuario.
    Huellas.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).values_list('id_huella', flat=True)

    Asistencias.objects.filter(
        huellas_id_huella__usuarios_id_usuario_id=id_usuario
    ).delete()

    # Huellas y usuario.
    Huellas.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).delete()

    usuario.delete()

    return True