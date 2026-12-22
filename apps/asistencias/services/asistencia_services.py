from collections import defaultdict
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

# Reglas de horario flexibles pero respetando el turno
ANTICIPACION_ENTRADA_HORAS = 2    # Permite marcar entrada hasta 2 horas antes del turno
MARGEN_SALIDA_ANTES_MINUTOS = 15  # Permite salir hasta 15 minutos antes de la hora de salida
MARGEN_SALIDA_DESPUES_HORAS = 3   # Permite marcar salida hasta 3 horas después (horas extra)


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
        obtener_asignaciones_vigentes(fecha, usuario=usuario).order_by('-fecha_inicio')
    )

    if not asignaciones:
        raise ValidationError(
            'El trabajador no tiene un horario asignado para este día.'
        )

    return asignaciones[0].horario_id_horario


def _validar_ventana_horario(horario, fecha, entrada_local, salida_local=None):
    entrada_programada = _fecha_hora_local(fecha, horario.hora_entrada)
    salida_programada = _fecha_hora_local(fecha, horario.hora_salida)

    inicio_entrada = entrada_programada - timedelta(hours=ANTICIPACION_ENTRADA_HORAS)

    if entrada_local < inicio_entrada:
        raise ValidationError(
            f'La entrada solo puede registrarse desde {ANTICIPACION_ENTRADA_HORAS} horas antes del inicio de jornada.'
        )

    if entrada_local >= salida_programada:
        raise ValidationError(
            'La entrada no puede registrarse después de haber finalizado el turno.'
        )

    if salida_local is not None:
        if salida_local <= entrada_local:
            raise ValidationError(
                'La salida debe ser posterior a la entrada.'
            )

        inicio_salida = salida_programada - timedelta(minutes=MARGEN_SALIDA_ANTES_MINUTOS)
        limite_salida = salida_programada + timedelta(hours=MARGEN_SALIDA_DESPUES_HORAS)

        if salida_local < inicio_salida:
            raise ValidationError(
                f'La salida solo se permite desde {MARGEN_SALIDA_ANTES_MINUTOS} minutos antes del fin de jornada.'
            )

        if salida_local > limite_salida:
            raise ValidationError(
                f'La salida solo se permite hasta {MARGEN_SALIDA_DESPUES_HORAS} horas después del fin de jornada.'
            )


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
    """
    Registra la primera marcación como entrada y la segunda como salida.

    La hora oficial de validación y almacenamiento es la del servidor
    (Django/Render), convertida a la zona horaria configurada en Django.
    El timestamp recibido del ESP32 se conserva para detectar reintentos
    idénticos, pero no se utiliza para decidir si el turno ya comenzó.
    """

    if not timezone.is_aware(fecha_hora_evento):
        raise ValidationError(
            'La fecha y hora enviada por el dispositivo debe incluir zona horaria.'
        )

    # Usar la hora del servidor evita que un reloj desincronizado del ESP32
    # provoque el mensaje incorrecto "Aún no inicia tu horario".
    ahora = timezone.now()
    evento = timezone.localtime(ahora)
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

        # Evitar procesar dos veces una petición idéntica del ESP32.
        if Asistencias.objects.filter(
            huellas_id_huella=huella,
            fecha_hora_evento=fecha_hora_evento
        ).exists():
            raise ValidationError(
                'Esta marcación ya fue recibida anteriormente.'
            )

        horario = _obtener_horario(usuario, fecha)

        entrada_programada = _fecha_hora_local(
            fecha,
            horario.hora_entrada
        )
        salida_programada = _fecha_hora_local(
            fecha,
            horario.hora_salida
        )

        inicio_entrada = (
            entrada_programada -
            timedelta(hours=ANTICIPACION_ENTRADA_HORAS)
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
                    f'Aún no inicia tu horario. Puedes marcar entrada '
                    f'desde las {inicio_entrada.strftime("%H:%M")}.'
                )

            if evento >= salida_programada:
                if not _crear_falta(
                    usuario,
                    fecha,
                    huella=huella,
                    hora_limite=salida_programada
                ):
                    raise ValidationError(
                        'No se pudo generar la falta porque el trabajador '
                        'no tiene una huella activa.'
                    )

                return {
                    'exito': False,
                    'mensaje': 'Tu turno ya finalizó. Se registró la falta.'
                }

            limite_puntualidad = (
                entrada_programada +
                timedelta(minutes=horario.tolerancia_min)
            )

            estado = (
                'PUNTUAL'
                if evento <= limite_puntualidad
                else 'TARDANZA'
            )

            asistencia = Asistencias.objects.create(
                fecha_hora_evento=ahora,
                tipo_evento='ENTRADA',
                confianza=confianza,
                estado_asistencia=estado,
                huellas_id_huella=huella
            )

            return {
                'exito': True,
                'mensaje': f'Entrada registrada ({estado}).',
                'tipo_evento': 'ENTRADA',
                'estado_asistencia': estado,
                'id_asistencia': asistencia.id_asistencia
            }

        # SEGUNDA MARCACIÓN: SALIDA
        inicio_salida = (
            salida_programada -
            timedelta(minutes=MARGEN_SALIDA_ANTES_MINUTOS)
        )
        limite_salida = (
            salida_programada +
            timedelta(hours=MARGEN_SALIDA_DESPUES_HORAS)
        )

        if evento < inicio_salida:
            raise ValidationError(
                f'Aún no es tu hora de salida '
                f'({horario.hora_salida.strftime("%H:%M")}).'
            )

        if evento > limite_salida:
            raise ValidationError(
                f'Se superó el límite máximo para marcar salida '
                f'({MARGEN_SALIDA_DESPUES_HORAS}h después).'
            )

        asistencia = Asistencias.objects.create(
            fecha_hora_evento=ahora,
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



def _validar_datos_jornada(usuario, fecha_entrada, estado_entrada, fecha_salida=None):
    if not timezone.is_aware(fecha_entrada):
        raise ValidationError(
            'La fecha de entrada debe incluir información de zona horaria.'
        )

    entrada = timezone.localtime(fecha_entrada)
    fecha = entrada.date()
    horario = _obtener_horario(usuario, fecha)

    # Si es FALTA, solo validamos que el trabajador tenga horario asignado ese día
    if estado_entrada == 'FALTA':
        return fecha

    if fecha_salida is None or not timezone.is_aware(fecha_salida):
        raise ValidationError(
            'Las fechas deben incluir información de zona horaria.'
        )

    salida = timezone.localtime(fecha_salida)

    if entrada.date() != salida.date():
        raise ValidationError(
            'La entrada y la salida deben pertenecer al mismo día.'
        )

    if salida <= entrada:
        raise ValidationError(
            'La salida debe ser posterior a la entrada.'
        )

    _validar_ventana_horario(horario, fecha, entrada, salida)

    return fecha


def crear_jornada_manual(
    usuario,
    fecha_hora_entrada,
    estado_entrada,
    fecha_hora_salida=None,
    estado_salida=None,
):
    if not usuario.estado:
        raise ValidationError('El trabajador se encuentra inactivo.')

    fecha = _validar_datos_jornada(
        usuario,
        fecha_hora_entrada,
        estado_entrada,
        fecha_hora_salida,
    )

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

        salida = None
        if estado_entrada != 'FALTA' and fecha_hora_salida:
            salida = Asistencias.objects.create(
                fecha_hora_evento=fecha_hora_salida,
                tipo_evento='SALIDA',
                confianza=1,
                estado_asistencia=estado_salida,
                huellas_id_huella=huella,
            )

        return entrada, salida


def _obtener_eventos_jornada(usuario, fecha):
    eventos = list(obtener_asistencias_jornada(usuario, fecha))

    entradas = [evento for evento in eventos if evento.tipo_evento == 'ENTRADA']
    salidas = [evento for evento in eventos if evento.tipo_evento == 'SALIDA']

    if len(entradas) > 1 or len(salidas) > 1:
        raise ValidationError(
            'La jornada contiene registros duplicados. '
            'Debe revisarse antes de modificarla.'
        )

    return (
        entradas[0] if entradas else None,
        salidas[0] if salidas else None,
    )


def actualizar_jornada_manual(
    usuario,
    fecha,
    fecha_hora_entrada,
    estado_entrada,
    fecha_hora_salida=None,
    estado_salida=None,
):
    nueva_fecha = _validar_datos_jornada(
        usuario,
        fecha_hora_entrada,
        estado_entrada,
        fecha_hora_salida,
    )

    with transaction.atomic():
        fechas_a_bloquear = sorted({fecha, nueva_fecha})
        for f in fechas_a_bloquear:
            _bloquear_jornada(usuario.id_usuario, f)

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

        # Si el nuevo estado es FALTA, eliminamos cualquier salida previa si existiera
        if estado_entrada == 'FALTA':
            if salida is not None:
                salida.delete()
                salida = None
        else:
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


def procesar_cierre_jornadas(ahora=None):
    """
    Genera faltas vencidas y salidas automáticas al finalizar cada jornada.
    Diseñado para llamarse periódicamente desde un Cronjob o comando.
    """
    ahora = timezone.localtime(ahora) if ahora else timezone.localtime()
    fecha = ahora.date()

    asignaciones = obtener_asignaciones_vigentes(fecha=fecha).order_by('-fecha_inicio')
    trabajadores = defaultdict(list)

    for asignacion in asignaciones:
        trabajadores[asignacion.usuarios_id_usuario_id].append(asignacion)

    faltas_creadas = 0
    salidas_creadas = 0

    for usuario_id, asignaciones_usuario in trabajadores.items():
        asignacion = asignaciones_usuario[0]
        usuario = asignacion.usuarios_id_usuario
        horario = asignacion.horario_id_horario

        try:
            with transaction.atomic():
                _bloquear_jornada(usuario.id_usuario, fecha)

                entrada_programada = _fecha_hora_local(fecha, horario.hora_entrada)
                salida_programada = _fecha_hora_local(fecha, horario.hora_salida)

                limite_entrada = salida_programada
                limite_salida = salida_programada + timedelta(hours=MARGEN_SALIDA_DESPUES_HORAS)

                asistencias = list(obtener_asistencias_jornada(usuario, fecha))
                entrada = next((a for a in asistencias if a.tipo_evento == 'ENTRADA'), None)
                salida = next((a for a in asistencias if a.tipo_evento == 'SALIDA'), None)

                # 1. Generar falta si terminó el turno y nunca marcó entrada
                if entrada is None and ahora >= limite_entrada:
                    if _crear_falta(usuario, fecha, hora_limite=limite_entrada):
                        faltas_creadas += 1

                # 2. Generar salida automática cuando pasa la hora de gracia tras finalizar la jornada
                elif (
                    entrada is not None
                    and entrada.estado_asistencia != 'FALTA'
                    and salida is None
                    and ahora >= limite_salida
                ):
                    entrada_local = timezone.localtime(entrada.fecha_hora_evento)
                    momento_salida = max(salida_programada, entrada_local)

                    Asistencias.objects.create(
                        fecha_hora_evento=momento_salida,
                        tipo_evento='SALIDA',
                        confianza=1,
                        estado_asistencia='REGISTRADA',
                        huellas_id_huella=entrada.huellas_id_huella
                    )
                    salidas_creadas += 1

        except Exception as error:
            print(f'Error procesando jornada de usuario {usuario_id}: {error}')

    return {
        'fecha': str(fecha),
        'faltas_creadas': faltas_creadas,
        'salidas_creadas': salidas_creadas,
    }
