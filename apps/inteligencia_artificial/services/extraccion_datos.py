

from datetime import datetime, timedelta

import pandas as pd

from django.db.models import Q
from django.utils import timezone

from apps.usuarios.models import Usuarios
from apps.asistencias.models import Asistencias
from apps.horarios.models import AsignacionHorario


DIAS_ANALISIS = 30


# =====================================================
# 1. PERIODO DE ANALISIS
# =====================================================

def obtener_periodo(fecha_fin=None):

    fecha_fin = fecha_fin or timezone.localdate()

    fecha_inicio = fecha_fin - timedelta(
        days=DIAS_ANALISIS - 1
    )

    return fecha_inicio, fecha_fin


# =====================================================
# 2. JORNADAS PROGRAMADAS
# =====================================================

def obtener_jornadas_programadas(fecha_inicio, fecha_fin):

    asignaciones = (
        AsignacionHorario.objects
        .filter(
            estado_asignacion=True,
            usuarios_id_usuario__estado=True,
            fecha_inicio__lte=fecha_fin
        )
        .filter(
            Q(fecha_fin__isnull=True) |
            Q(fecha_fin__gte=fecha_inicio)
        )
        .select_related(
            'usuarios_id_usuario',
            'horario_id_horario'
        )
        .prefetch_related('asignaciondias_set')
    )

    jornadas = {}

    fecha = fecha_inicio

    while fecha <= fecha_fin:

        dia_semana = fecha.isoweekday()

        for asignacion in asignaciones:

            if asignacion.fecha_inicio > fecha:
                continue

            if (
                asignacion.fecha_fin
                and asignacion.fecha_fin < fecha
            ):
                continue

            dias = {
                dia.dia_semana
                for dia in asignacion.asignaciondias_set.all()
            }

            if dia_semana not in dias:
                continue

            usuario_id = asignacion.usuarios_id_usuario_id

            clave = (usuario_id, fecha)

            # Una jornada por trabajador y fecha.
            # Si existen asignaciones superpuestas,
            # prevalecerá la última asignación recorrida.
            jornadas[clave] = {
                'usuario_id': usuario_id,
                'fecha': fecha,
                'horario': asignacion.horario_id_horario,
            }

        fecha += timedelta(days=1)

    return jornadas


# =====================================================
# 3. CONSULTAR ASISTENCIAS
# =====================================================

def obtener_asistencias(fecha_inicio, fecha_fin):

    inicio = timezone.make_aware(
        datetime.combine(
            fecha_inicio,
            datetime.min.time()
        )
    )

    fin = timezone.make_aware(
        datetime.combine(
            fecha_fin + timedelta(days=1),
            datetime.min.time()
        )
    )

    return (
        Asistencias.objects
        .filter(
            tipo_evento='ENTRADA',
            fecha_hora_evento__gte=inicio,
            fecha_hora_evento__lt=fin
        )
        .select_related(
            'huellas_id_huella',
            'huellas_id_huella__usuarios_id_usuario'
        )
        .order_by('fecha_hora_evento')
    )


# =====================================================
# 4. CALCULAR MINUTOS DE TARDANZA
# =====================================================

def calcular_minutos_tardanza(asistencia, jornada):

    fecha = jornada['fecha']
    horario = jornada['horario']

    hora_programada = timezone.make_aware(
        datetime.combine(
            fecha,
            horario.hora_entrada
        )
    )

    hora_real = timezone.localtime(
        asistencia.fecha_hora_evento
    )

    diferencia = (
        hora_real - hora_programada
    ).total_seconds() / 60

    minutos = max(
        0,
        int(diferencia) - horario.tolerancia_min
    )

    return minutos


# =====================================================
# 5. CONSOLIDAR EVENTOS POR JORNADA
# =====================================================

def consolidar_asistencias(jornadas, asistencias):

    eventos = {}

    for asistencia in asistencias:

        usuario_id = (
            asistencia.huellas_id_huella.usuarios_id_usuario_id
        )

        fecha = timezone.localtime(
            asistencia.fecha_hora_evento
        ).date()

        clave = (usuario_id, fecha)

        if clave not in jornadas:
            continue

        eventos.setdefault(clave, []).append(asistencia)

    resultados = {}

    for clave, jornada in jornadas.items():

        usuario_id, fecha = clave

        registros = eventos.get(clave, [])

        if usuario_id not in resultados:

            resultados[usuario_id] = {
                'dias_programados': 0,
                'dias_asistidos': 0,
                'dias_puntuales': 0,
                'tardanzas': 0,
                'faltas_injustificadas': 0,
                'faltas_justificadas': 0,
                'jornadas_pendientes': 0,
                'minutos_tardanza_total': 0,
            }

        datos = resultados[usuario_id]

        datos['dias_programados'] += 1

        estados = {
            registro.estado_asistencia
            for registro in registros
        }

        # La justificacion aprobada tiene prioridad.
        if 'JUSTIFICADO' in estados:

            datos['faltas_justificadas'] += 1
            continue

        # Si no existe entrada válida, verificar la falta.
        entradas_validas = [
            registro
            for registro in registros
            if registro.estado_asistencia in (
                'PUNTUAL',
                'TARDANZA',
                'REGISTRADA'
            )
        ]

        if entradas_validas:

            # Se considera la primera entrada del día.
            primera_entrada = entradas_validas[0]

            datos['dias_asistidos'] += 1

            estado = primera_entrada.estado_asistencia

            if estado == 'TARDANZA':

                datos['tardanzas'] += 1

                datos['minutos_tardanza_total'] += (
                    calcular_minutos_tardanza(
                        primera_entrada,
                        jornada
                    )
                )

            elif estado == 'PUNTUAL':

                datos['dias_puntuales'] += 1

            else:

                # REGISTRADA: determinar según horario.
                minutos = calcular_minutos_tardanza(
                    primera_entrada,
                    jornada
                )

                if (
                    timezone.localtime(
                        primera_entrada.fecha_hora_evento
                    ).time()
                    >
                    (
                        datetime.combine(
                            fecha,
                            jornada['horario'].hora_entrada
                        ) + timedelta(
                            minutes=jornada['horario'].tolerancia_min
                        )
                    ).time()
                ):

                    datos['tardanzas'] += 1
                    datos['minutos_tardanza_total'] += minutos

                else:

                    datos['dias_puntuales'] += 1

        elif 'FALTA' in estados:

            datos['faltas_injustificadas'] += 1

        else:

            # No existe marcacion ni falta procesada.
            datos['jornadas_pendientes'] += 1

    return resultados


# =====================================================
# 6. GENERAR INDICADORES Y DATAFRAME
# =====================================================

def generar_dataframe_asistencias(fecha_fin=None):

    fecha_inicio, fecha_fin = obtener_periodo(fecha_fin)

    jornadas = obtener_jornadas_programadas(
        fecha_inicio,
        fecha_fin
    )

    asistencias = obtener_asistencias(
        fecha_inicio,
        fecha_fin
    )

    resultados = consolidar_asistencias(
        jornadas,
        asistencias
    )

    usuarios_ids = {
        usuario_id
        for usuario_id, fecha in jornadas
    }

    usuarios = {
        usuario.id_usuario: usuario
        for usuario in Usuarios.objects.filter(
            id_usuario__in=usuarios_ids
        )
    }

    filas = []

    for usuario_id, datos in resultados.items():

        evaluadas = (
            datos['dias_asistidos']
            + datos['faltas_injustificadas']
        )

        asistencia = datos['dias_asistidos']
        tardanzas = datos['tardanzas']
        faltas = datos['faltas_injustificadas']

        filas.append({

            'id_usuario': usuario_id,

            'nombre': usuarios[usuario_id].get_full_name(),

            **datos,

            'jornadas_evaluadas': evaluadas,

            'porcentaje_asistencia': round(
                asistencia / evaluadas * 100, 2
            ) if evaluadas else 0,

            'porcentaje_tardanzas': round(
                tardanzas / evaluadas * 100, 2
            ) if evaluadas else 0,

            'porcentaje_faltas': round(
                faltas / evaluadas * 100, 2
            ) if evaluadas else 0,

        })

    columnas = [
        'id_usuario',
        'nombre',
        'dias_programados',
        'dias_asistidos',
        'dias_puntuales',
        'tardanzas',
        'faltas_injustificadas',
        'faltas_justificadas',
        'jornadas_pendientes',
        'minutos_tardanza_total',
        'jornadas_evaluadas',
        'porcentaje_asistencia',
        'porcentaje_tardanzas',
        'porcentaje_faltas',
    ]

    return pd.DataFrame(filas, columns=columnas)
