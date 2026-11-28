from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from apps.huellas.models import Huellas
from apps.asistencias.models import Asistencias
from apps.horarios.selectors.horario_selectors import obtener_asignaciones_vigentes
from apps.asistencias.selectors.asistencia_selectors import (
    obtener_huella_activa,
    obtener_asistencias_jornada,
)

ANTICIPACION_ENTRADA_MIN = 20
TIEMPO_MINIMO_SALIDA_HORAS = 2
PLAZO_ENTRADA_HORAS = 2


def _fecha_hora_local(fecha, hora):
    return timezone.make_aware(
        datetime.combine(fecha, hora),
        timezone.get_current_timezone()
    )


def _bloquear_jornada(usuario_id, fecha):
    clave = (usuario_id << 32) | fecha.toordinal()

    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT pg_advisory_xact_lock(%s)',
            [clave]
        )


def _obtener_horario(usuario, fecha):
    asignaciones = list(
        obtener_asignaciones_vigentes(fecha, usuario=usuario)
    )

    if not asignaciones:
        raise ValidationError(
            'El trabajador no tiene un horario asignado para este día.'
        )

    if len(asignaciones) > 1:
        raise ValidationError(
            'El trabajador tiene más de una asignación de horario vigente '
            'para este día. Debe revisarse su programación.'
        )

    return asignaciones[0].horario_id_horario


def _crear_falta(usuario, fecha, huella=None, hora_limite=None):
    huella = huella or obtener_huella_activa(usuario)

    if huella is None:
        return False

    Asistencias.objects.create(
        fecha_hora_evento=hora_limite or timezone.now(),
        tipo_evento='ENTRADA',
        confianza=1,
        estado_asistencia='FALTA',
        huellas_id_huella=huella
    )

    return True


def registrar_marcacion(
    huella_id_sensor,
    confianza,
    fecha_hora_evento
):
    if not timezone.is_aware(fecha_hora_evento):
        raise ValidationError(
            'La fecha y hora de la marcación debe incluir zona horaria.'
        )

    evento = timezone.localtime(fecha_hora_evento)
    fecha = evento.date()

    with transaction.atomic():
        huella = (
            Huellas.objects
            .select_related('usuarios_id_usuario')
            .filter(
                huella_id_sensor=huella_id_sensor,
                estado_huella=True
            )
            .first()
        )

        if huella is None:
            raise ValidationError(
                'La huella no existe o se encuentra desactivada.'
            )

        usuario = huella.usuarios_id_usuario

        if not usuario.estado:
            raise ValidationError(
                'El trabajador se encuentra inactivo.'
            )

        _bloquear_jornada(usuario.id_usuario, fecha)

        # Evita procesar dos veces una misma petición del ESP32.
        if Asistencias.objects.filter(
            huellas_id_huella=huella,
            fecha_hora_evento=fecha_hora_evento
        ).exists():
            raise ValidationError(
                'Esta marcación ya fue recibida anteriormente.'
            )

        horario = _obtener_horario(usuario, fecha)

        entrada_programada = _fecha_hora_local(
            fecha, horario.hora_entrada
        )
        salida_programada = _fecha_hora_local(
            fecha, horario.hora_salida
        )

        limite_entrada = entrada_programada + timedelta(
            hours=PLAZO_ENTRADA_HORAS
        )

        inicio_entrada = entrada_programada - timedelta(
            minutes=ANTICIPACION_ENTRADA_MIN
        )

        asistencias = list(
            obtener_asistencias_jornada(usuario, fecha)
        )

        entrada = next(
            (a for a in asistencias if a.tipo_evento == 'ENTRADA'),
            None
        )

        salida = next(
            (a for a in asistencias if a.tipo_evento == 'SALIDA'),
            None
        )

        if entrada and entrada.estado_asistencia == 'FALTA':
            raise ValidationError(
                'La jornada ya fue registrada como falta.'
            )

        if salida:
            raise ValidationError(
                'La jornada ya tiene una salida registrada.'
            )

        # PRIMERA MARCACIÓN: ENTRADA

        if entrada is None:
            if evento < inicio_entrada:
                raise ValidationError(
                    'Todavía no comienza el periodo permitido para marcar entrada.'
                )

            if evento >= limite_entrada:
                if not _crear_falta(
                    usuario,
                    fecha,
                    huella=huella,
                    hora_limite=limite_entrada
                ):
                    raise ValidationError(
                        'No se pudo generar la falta porque el trabajador '
                        'no tiene una huella activa.'
                    )

                return {
                    'exito': False,
                    'mensaje': 'Se superó el plazo de entrada. Se registró la falta.'
                }

            limite_puntualidad = entrada_programada + timedelta(
                minutes=horario.tolerancia_min
            )

            estado = (
                'PUNTUAL'
                if evento <= limite_puntualidad
                else 'TARDANZA'
            )

            asistencia = Asistencias.objects.create(
                fecha_hora_evento=fecha_hora_evento,
                tipo_evento='ENTRADA',
                confianza=confianza,
                estado_asistencia=estado,
                huellas_id_huella=huella
            )

            return {
                'exito': True,
                'mensaje': 'Entrada registrada correctamente.',
                'tipo_evento': 'ENTRADA',
                'estado_asistencia': estado,
                'id_asistencia': asistencia.id_asistencia
            }

        # SEGUNDA MARCACIÓN: SALIDA

        salida_minima = (
            entrada.fecha_hora_evento
            + timedelta(hours=TIEMPO_MINIMO_SALIDA_HORAS)
        )

        if evento < salida_minima:
            raise ValidationError(
                'La salida solamente puede registrarse después de '
                '2 horas desde la entrada.'
            )

        asistencia = Asistencias.objects.create(
            fecha_hora_evento=fecha_hora_evento,
            tipo_evento='SALIDA',
            confianza=confianza,
            estado_asistencia='REGISTRADA',
            huellas_id_huella=huella
        )

        return {
            'exito': True,
            'mensaje': 'Salida registrada correctamente.',
            'tipo_evento': 'SALIDA',
            'estado_asistencia': 'REGISTRADA',
            'id_asistencia': asistencia.id_asistencia
        }
        
def _validar_datos_jornada(fecha_entrada, fecha_salida):
    if not timezone.is_aware(fecha_entrada) or not timezone.is_aware(fecha_salida):
        raise ValidationError(
            'Las fechas deben incluir información de zona horaria.'
        )

    entrada = timezone.localtime(fecha_entrada)
    salida = timezone.localtime(fecha_salida)

    if entrada.date() != salida.date():
        raise ValidationError(
            'La entrada y la salida deben pertenecer al mismo día.'
        )

    if salida <= entrada:
        raise ValidationError(
            'La salida debe ser posterior a la entrada.'
        )

    if salida - entrada < timedelta(hours=2):
        raise ValidationError(
            'La jornada debe tener una duración mínima de dos horas.'
        )

    return entrada.date()


def _obtener_eventos_jornada(usuario, fecha):
    eventos = list(obtener_asistencias_jornada(usuario, fecha))

    entradas = [
        evento for evento in eventos
        if evento.tipo_evento == 'ENTRADA'
    ]

    salidas = [
        evento for evento in eventos
        if evento.tipo_evento == 'SALIDA'
    ]

    if len(entradas) > 1 or len(salidas) > 1:
        raise ValidationError(
            'La jornada contiene registros duplicados. '
            'Debe revisarse antes de modificarla.'
        )

    return (
        entradas[0] if entradas else None,
        salidas[0] if salidas else None,
    )


def crear_jornada_manual(
    usuario,
    fecha_hora_entrada,
    estado_entrada,
    fecha_hora_salida,
    estado_salida,
):
    fecha = _validar_datos_jornada(
        fecha_hora_entrada,
        fecha_hora_salida,
    )

    if not usuario.estado:
        raise ValidationError('El trabajador se encuentra inactivo.')

    with transaction.atomic():
        _bloquear_jornada(usuario.id_usuario, fecha)

        if obtener_asistencias_jornada(usuario, fecha).exists():
            raise ValidationError(
                'El trabajador ya tiene registros de asistencia para esa fecha.'
            )

        huella = obtener_huella_activa(usuario)

        if huella is None:
            raise ValidationError(
                'El trabajador no tiene una huella activa para asociar la jornada.'
            )

        entrada = Asistencias.objects.create(
            fecha_hora_evento=fecha_hora_entrada,
            tipo_evento='ENTRADA',
            confianza=1,
            estado_asistencia=estado_entrada,
            huellas_id_huella=huella,
        )

        salida = Asistencias.objects.create(
            fecha_hora_evento=fecha_hora_salida,
            tipo_evento='SALIDA',
            confianza=1,
            estado_asistencia=estado_salida,
            huellas_id_huella=huella,
        )

        return entrada, salida


# def actualizar_jornada_manual(
#     usuario,
#     fecha,
#     fecha_hora_entrada,
#     estado_entrada,
#     fecha_hora_salida,
#     estado_salida,
# ):
#     fecha_validada = _validar_datos_jornada(
#         fecha_hora_entrada,
#         fecha_hora_salida,
#     )

#     if fecha_validada != fecha:
#         raise ValidationError(
#             'Las fechas modificadas deben conservar el día de la jornada.'
#         )

#     with transaction.atomic():
#         _bloquear_jornada(usuario.id_usuario, fecha)

#         entrada, salida = _obtener_eventos_jornada(usuario, fecha)

#         if entrada is None and salida is None:
#             raise ValidationError(
#                 'No existen registros para modificar en esta jornada.'
#             )

#         huella = (
#             entrada.huellas_id_huella if entrada
#             else salida.huellas_id_huella
#         )

#         if entrada is None:
#             entrada = Asistencias.objects.create(
#                 fecha_hora_evento=fecha_hora_entrada,
#                 tipo_evento='ENTRADA',
#                 confianza=1,
#                 estado_asistencia=estado_entrada,
#                 huellas_id_huella=huella,
#             )
#         else:
#             entrada.fecha_hora_evento = fecha_hora_entrada
#             entrada.estado_asistencia = estado_entrada
#             entrada.save(update_fields=[
#                 'fecha_hora_evento',
#                 'estado_asistencia',
#             ])

#         if salida is None:
#             salida = Asistencias.objects.create(
#                 fecha_hora_evento=fecha_hora_salida,
#                 tipo_evento='SALIDA',
#                 confianza=1,
#                 estado_asistencia=estado_salida,
#                 huellas_id_huella=huella,
#             )
#         else:
#             salida.fecha_hora_evento = fecha_hora_salida
#             salida.estado_asistencia = estado_salida
#             salida.save(update_fields=[
#                 'fecha_hora_evento',
#                 'estado_asistencia',
#             ])

#         return entrada, salida

def actualizar_jornada_manual(
    usuario,
    fecha,
    fecha_hora_entrada,
    estado_entrada,
    fecha_hora_salida,
    estado_salida,
):
    nueva_fecha = _validar_datos_jornada(
        fecha_hora_entrada,
        fecha_hora_salida,
    )

    with transaction.atomic():
        # Bloqueamos en orden ascendente para evitar deadlocks en PostgreSQL
        fechas_a_bloquear = sorted({fecha, nueva_fecha})
        for f in fechas_a_bloquear:
            _bloquear_jornada(usuario.id_usuario, f)

        # Si se cambió el día, verificamos que la fecha destino esté libre
        if nueva_fecha != fecha:
            if obtener_asistencias_jornada(usuario, nueva_fecha).exists():
                raise ValidationError(
                    'El trabajador ya tiene registros de asistencia en la nueva fecha seleccionada.'
                )

        entrada, salida = _obtener_eventos_jornada(usuario, fecha)

        if entrada is None and salida is None:
            raise ValidationError(
                'No existen registros para modificar en esta jornada.'
            )

        huella = (
            entrada.huellas_id_huella if entrada
            else salida.huellas_id_huella
        )

        if entrada is None:
            entrada = Asistencias.objects.create(
                fecha_hora_evento=fecha_hora_entrada,
                tipo_evento='ENTRADA',
                confianza=1,
                estado_asistencia=estado_entrada,
                huellas_id_huella=huella,
            )
        else:
            entrada.fecha_hora_evento = fecha_hora_entrada
            entrada.estado_asistencia = estado_entrada
            entrada.save(update_fields=[
                'fecha_hora_evento',
                'estado_asistencia',
            ])

        if salida is None:
            salida = Asistencias.objects.create(
                fecha_hora_evento=fecha_hora_salida,
                tipo_evento='SALIDA',
                confianza=1,
                estado_asistencia=estado_salida,
                huellas_id_huella=huella,
            )
        else:
            salida.fecha_hora_evento = fecha_hora_salida
            salida.estado_asistencia = estado_salida
            salida.save(update_fields=[
                'fecha_hora_evento',
                'estado_asistencia',
            ])

        return entrada, salida


def eliminar_jornada_manual(usuario, fecha):
    with transaction.atomic():
        _bloquear_jornada(usuario.id_usuario, fecha)

        eventos = obtener_asistencias_jornada(usuario, fecha)

        if not eventos.exists():
            raise ValidationError(
                'No existen registros para eliminar en esta jornada.'
            )

        eliminados, _ = eventos.delete()

        return eliminados