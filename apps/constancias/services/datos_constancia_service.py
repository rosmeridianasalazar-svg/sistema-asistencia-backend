from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.usuarios.models import Usuarios
from apps.asistencias.models import Asistencias
from apps.horarios.models import AsignacionHorario
from apps.respaldos.services.calculo_horas import calcular_jornadas


def listar_practicantes():
    return Usuarios.objects.filter(
        id_rol__nombre__iexact='Practicante',
        estado=True
    ).order_by('apellido_paterno', 'apellido_materno', 'nombre')


# def obtener_periodo_practicante(id_usuario):
#     asignaciones = AsignacionHorario.objects.filter(
#         usuarios_id_usuario_id=id_usuario,
#         estado_asignacion=True
#     ).order_by('-fecha_inicio')

#     if not asignaciones.exists():
#         raise ValidationError('El practicante no tiene un periodo asignado.')

#     if asignaciones.count() > 1:
#         raise ValidationError(
#             'El practicante tiene varias asignaciones activas. '
#             'Se debe determinar cuál corresponde a su periodo de prácticas.'
#         )

#     return asignaciones.select_related('horario_id_horario').first()
def obtener_periodo_practicante(id_usuario):
    asignacion = (
        AsignacionHorario.objects.filter(
            usuarios_id_usuario_id=id_usuario, estado_asignacion=True
        )
        .select_related('horario_id_horario')
        .order_by('-fecha_inicio')
        .first()
    )

    if not asignacion:
        raise ValidationError('El practicante no tiene un periodo asignado.')

    return asignacion

def calcular_horas_periodo(asistencias, inicio, fin):
    calculo = calcular_jornadas(asistencias)
    jornadas = []
    total = Decimal('0.00')

    for jornada in calculo['jornadas']:
        entrada = jornada['entrada']
        salida = jornada['salida']

        if jornada['estado'] != 'COMPLETA':
            fecha_evento = entrada or salida

            if fecha_evento and inicio <= fecha_evento < fin:
                jornadas.append(jornada)
            continue

        inicio_jornada = max(entrada, inicio)
        fin_jornada = min(salida, fin)

        if inicio_jornada >= fin_jornada:
            continue

        segundos = (fin_jornada - inicio_jornada).total_seconds()
        horas = (
            Decimal(str(segundos)) / Decimal('3600')
        ).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        jornadas.append({
            **jornada,
            'horas': float(horas),
            'entrada_periodo': inicio_jornada,
            'salida_periodo': fin_jornada
        })
        total += horas

    return {
        'jornadas': jornadas,
        'total_horas': float(total),
        'dias_completos': sum(
            j['estado'] == 'COMPLETA' for j in jornadas
        ),
        'jornadas_incompletas': sum(
            j['estado'] != 'COMPLETA' for j in jornadas
        )
    }


def obtener_datos_practicante(id_usuario):
    usuario = Usuarios.objects.filter(
        id_usuario=id_usuario,
        id_rol__nombre__iexact='Practicante',
        estado=True
    ).first()

    if not usuario:
        raise ValidationError('El practicante no existe o está inactivo.')

    asignacion = obtener_periodo_practicante(id_usuario)

    fecha_inicio = asignacion.fecha_inicio
    fecha_fin = asignacion.fecha_fin

    if not fecha_inicio or not fecha_fin:
        raise ValidationError('La asignación no tiene un periodo completo.')

    if fecha_inicio > fecha_fin:
        raise ValidationError('El periodo asignado tiene fechas incorrectas.')

    zona = timezone.get_current_timezone()
    inicio = timezone.make_aware(
        datetime.combine(fecha_inicio, datetime.min.time()), zona
    )
    fin = timezone.make_aware(
        datetime.combine(fecha_fin + timedelta(days=1), datetime.min.time()),
        zona
    )

    asistencias = Asistencias.objects.filter(
        huellas_id_huella__usuarios_id_usuario_id=id_usuario,
        fecha_hora_evento__gte=inicio - timedelta(hours=24),
        fecha_hora_evento__lt=fin + timedelta(hours=24)
    ).select_related(
        'huellas_id_huella'
    ).order_by('fecha_hora_evento', 'id_asistencia')

    calculo = calcular_horas_periodo(list(asistencias), inicio, fin)

    # if calculo['total_horas'] <= 0:
    #     raise ValidationError(
    #         'El practicante no cuenta con horas acumuladas para emitir una constancia.'
    #     )
    if round(calculo['total_horas']) <= 0:
        raise ValidationError(
        'El practicante no cuenta con horas acumuladas para emitir una constancia.'
    )

    eventos_periodo = asistencias.filter(
        fecha_hora_evento__gte=inicio,
        fecha_hora_evento__lt=fin
    )

    return {
        'usuario': {
            'id_usuario': usuario.id_usuario,
            'nombre_completo': usuario.get_full_name(),
            'dni': usuario.dni
        },
        'periodo': {
            'fecha_inicio': fecha_inicio,
            'fecha_fin': fecha_fin
        },
        'asistencia': {
            'total_horas': calculo['total_horas'],
            'dias_completos': calculo['dias_completos'],
            'jornadas_incompletas': calculo['jornadas_incompletas'],
            'puntuales': eventos_periodo.filter(
                estado_asistencia='PUNTUAL'
            ).count(),
            'tardanzas': eventos_periodo.filter(
                estado_asistencia='TARDANZA'
            ).count(),
            'faltas': eventos_periodo.filter(
                estado_asistencia='FALTA'
            ).count()
        },
        'jornadas': calculo['jornadas'],
        'horario': asignacion.horario_id_horario.nombre
    }