from django.core.exceptions import ValidationError
from django.db import transaction

from apps.sustentaciones.models import Sustentaciones
from apps.asistencias.models import Asistencias


ESTADOS_ACTIVOS = ['PENDIENTE', 'APROBADA']


def obtener_faltas(usuario=None):
    """Obtiene las faltas registradas del personal."""

    queryset = Asistencias.objects.filter(
        tipo_evento='ENTRADA',
        estado_asistencia='FALTA'
    ).select_related(
        'huellas_id_huella',
        'huellas_id_huella__usuarios_id_usuario'
    )

    if usuario is not None:
        queryset = queryset.filter(
            huellas_id_huella__usuarios_id_usuario=usuario
        )

    return queryset.order_by('-fecha_hora_evento')


@transaction.atomic
def registrar_sustentacion(
    asistencia_id,
    fecha_sustentacion,
    titulo,
    descripcion,
    usuario_solicitante,
    es_administrador=False
):
    """Registra una justificación asociada a una falta."""

    asistencia = Asistencias.objects.select_for_update().filter(
        id_asistencia=asistencia_id,
        tipo_evento='ENTRADA',
        estado_asistencia='FALTA'
    ).select_related(
        'huellas_id_huella',
        'huellas_id_huella__usuarios_id_usuario'
    ).first()

    if asistencia is None:
        raise ValidationError(
            'La asistencia seleccionada no corresponde a una falta válida.'
        )

    # El titular se obtiene de la asistencia seleccionada.
    trabajador = asistencia.huellas_id_huella.usuarios_id_usuario

    if not es_administrador and trabajador.id_usuario != usuario_solicitante.id_usuario:
        raise ValidationError(
            'Solo puedes justificar tus propias faltas.'
        )

    # Evita solicitudes pendientes o ya aprobadas para la misma falta.
    existe = Sustentaciones.objects.filter(
        asistencias_id_asistencia=asistencia,
        estado_sustentacion__in=ESTADOS_ACTIVOS
    ).exists()

    if existe:
        raise ValidationError(
            'Esta falta ya tiene una justificación pendiente o aprobada.'
        )

    return Sustentaciones.objects.create(
        fecha_sustentacion=fecha_sustentacion,
        titulo=titulo,
        descripcion=descripcion,
        estado_sustentacion='PENDIENTE',
        usuarios_id_usuario=trabajador,
        asistencias_id_asistencia=asistencia
    )


@transaction.atomic
def verificar_sustentacion(id_sustentacion, nuevo_estado):
    """Aprueba o rechaza una justificación."""

    if nuevo_estado not in ['APROBADA', 'RECHAZADA']:
        raise ValidationError('El estado indicado no es válido.')

    sustentacion = Sustentaciones.objects.select_for_update().filter(
        id_sustentacion=id_sustentacion
    ).first()

    if sustentacion is None:
        raise ValidationError('La sustentación no existe.')

    if sustentacion.estado_sustentacion != 'PENDIENTE':
        raise ValidationError(
            'Esta sustentación ya fue revisada.'
        )

    asistencia = sustentacion.asistencias_id_asistencia

    if nuevo_estado == 'APROBADA':
        asistencia = Asistencias.objects.select_for_update().filter(
            id_asistencia=asistencia.id_asistencia
        ).first()

        if asistencia is None or asistencia.estado_asistencia != 'FALTA':
            raise ValidationError(
                'La falta ya no se encuentra disponible para justificar.'
            )

        asistencia.estado_asistencia = 'JUSTIFICADO'
        asistencia.save(update_fields=['estado_asistencia'])

    sustentacion.estado_sustentacion = nuevo_estado
    sustentacion.save(update_fields=['estado_sustentacion'])

@transaction.atomic
def editar_sustentacion(id_sustentacion, datos):
    """Actualiza los datos descriptivos de una sustentación."""

    sustentacion = Sustentaciones.objects.select_for_update().filter(
        id_sustentacion=id_sustentacion
    ).first()

    if sustentacion is None:
        raise ValidationError('La sustentación no existe.')

    sustentacion.fecha_sustentacion = datos.get(
        'fecha_sustentacion',
        sustentacion.fecha_sustentacion
    )
    sustentacion.titulo = datos.get('titulo', sustentacion.titulo)
    sustentacion.descripcion = datos.get(
        'descripcion',
        sustentacion.descripcion
    )

    sustentacion.save(update_fields=[
        'fecha_sustentacion',
        'titulo',
        'descripcion'
    ])

    return sustentacion


@transaction.atomic
def eliminar_sustentacion(id_sustentacion):
    """Elimina una sustentación y revierte su falta si estaba aprobada."""

    sustentacion = Sustentaciones.objects.select_for_update().filter(
        id_sustentacion=id_sustentacion
    ).first()

    if sustentacion is None:
        raise ValidationError('La sustentación no existe.')

    asistencia = sustentacion.asistencias_id_asistencia

    if (
        sustentacion.estado_sustentacion == 'APROBADA'
        and asistencia is not None
    ):
        asistencia = Asistencias.objects.select_for_update().filter(
            id_asistencia=asistencia.id_asistencia
        ).first()

        if asistencia and asistencia.estado_asistencia == 'JUSTIFICADO':
            asistencia.estado_asistencia = 'FALTA'
            asistencia.save(update_fields=['estado_asistencia'])

    sustentacion.delete()

    return True
    return sustentacion