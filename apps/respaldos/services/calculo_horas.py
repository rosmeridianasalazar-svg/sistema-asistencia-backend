from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP  # <-- 1. AGREGA ESTA LÍNEA
from django.utils import timezone


def calcular_jornadas(asistencias):
    eventos = sorted(
        asistencias,
        key=lambda a: (
            a.fecha_hora_evento,
            a.id_asistencia
        )
    )

    jornadas = []
    entrada = None

    for asistencia in eventos:
        fecha = timezone.localtime(
            asistencia.fecha_hora_evento
        )

        if asistencia.tipo_evento == 'ENTRADA':
            if entrada:
                jornadas.append({
                    'fecha': timezone.localtime(
                        entrada.fecha_hora_evento
                    ).date(),
                    'entrada': entrada.fecha_hora_evento,
                    'salida': None,
                    'horas': None,
                    'estado': 'ENTRADA SIN SALIDA'
                })
            entrada = asistencia

        elif asistencia.tipo_evento == 'SALIDA':
            if not entrada:
                jornadas.append({
                    'fecha': fecha.date(),
                    'entrada': None,
                    'salida': asistencia.fecha_hora_evento,
                    'horas': None,
                    'estado': 'SALIDA SIN ENTRADA'
                })
                continue

            inicio = entrada.fecha_hora_evento
            fin = asistencia.fecha_hora_evento
            duracion = fin - inicio

            if (
                duracion.total_seconds() <= 0
                or duracion > timedelta(hours=24)
            ):
                horas = None
                estado = 'MARCACIONES INCONSISTENTES'
            else:
                # <-- 2. CAMBIA ESTAS LÍNEAS (Redondeo exacto a 2 decimales)
                horas_exactas = Decimal(duracion.total_seconds()) / Decimal(3600)
                horas = float(horas_exactas.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
                estado = 'COMPLETA'

            jornadas.append({
                'fecha': timezone.localtime(inicio).date(),
                'entrada': inicio,
                'salida': fin if horas is not None else None,
                'horas': horas,
                'estado': estado
            })
            entrada = None

    if entrada:
        jornadas.append({
            'fecha': timezone.localtime(
                entrada.fecha_hora_evento
            ).date(),
            'entrada': entrada.fecha_hora_evento,
            'salida': None,
            'horas': None,
            'estado': 'ENTRADA SIN SALIDA'
        })

    # <-- 3. CAMBIA EL CÁLCULO DE TOTAL_HORAS ANTES DEL RETURN
    suma_horas = sum(Decimal(str(j['horas'] or 0)) for j in jornadas)
    # total_horas_redondeado = float(suma_horas.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
    total_horas_redondeado = int(Decimal(str(suma_horas)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

    return {
        'jornadas': jornadas,
        'total_horas': total_horas_redondeado,
        'dias_completos': sum(
            j['estado'] == 'COMPLETA' for j in jornadas
        ),
        'jornadas_incompletas': sum(
            j['estado'] != 'COMPLETA' for j in jornadas
        )
    }
