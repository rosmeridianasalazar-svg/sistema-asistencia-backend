from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from apps.asistencias.models import Asistencias
from apps.huellas.models import Huellas
from apps.usuarios.models import Usuarios
# centralizamos las consultas a Supabase mediante Django ORM
# También corregimos el resumen para que el administrador pueda 
# ver a los trabajadores que tienen registros

def obtener_asistencias(
    usuario=None,
    fecha=None,
    fecha_inicio=None,
    fecha_fin=None,
    tipo_evento=None,
    estado=None,
    busqueda=None,
):
    queryset = Asistencias.objects.select_related(
        'huellas_id_huella',
        'huellas_id_huella__usuarios_id_usuario',
        'huellas_id_huella__usuarios_id_usuario__id_rol',
    )

    if usuario is not None:
        queryset = queryset.filter(
            huellas_id_huella__usuarios_id_usuario=usuario
        )

    if fecha:
        inicio = timezone.make_aware(
            datetime.combine(fecha, time.min)
        )
        fin = inicio + timedelta(days=1)
        queryset = queryset.filter(
            fecha_hora_evento__gte=inicio,
            fecha_hora_evento__lt=fin,
        )

    if fecha_inicio:
        inicio = timezone.make_aware(
            datetime.combine(fecha_inicio, time.min)
        )
        queryset = queryset.filter(fecha_hora_evento__gte=inicio)

    if fecha_fin:
        fin = timezone.make_aware(
            datetime.combine(fecha_fin + timedelta(days=1), time.min)
        )
        queryset = queryset.filter(fecha_hora_evento__lt=fin)

    if tipo_evento:
        queryset = queryset.filter(tipo_evento=tipo_evento)

    if estado:
        queryset = queryset.filter(estado_asistencia=estado)

    if busqueda:
        queryset = queryset.filter(
            Q(huellas_id_huella__usuarios_id_usuario__nombre__icontains=busqueda)
            | Q(huellas_id_huella__usuarios_id_usuario__apellido_paterno__icontains=busqueda)
            | Q(huellas_id_huella__usuarios_id_usuario__apellido_materno__icontains=busqueda)
            | Q(huellas_id_huella__usuarios_id_usuario__dni__icontains=busqueda)
        )

    return queryset.order_by('fecha_hora_evento', 'id_asistencia')


def obtener_asistencia_por_id(id_asistencia, usuario=None):
    return obtener_asistencias(usuario=usuario).filter(
        id_asistencia=id_asistencia
    ).first()


def obtener_asistencias_jornada(usuario, fecha):
    inicio = timezone.make_aware(
        datetime.combine(fecha, time.min)
    )
    fin = inicio + timedelta(days=1)

    return (
        Asistencias.objects
        .filter(
            huellas_id_huella__usuarios_id_usuario=usuario,
            fecha_hora_evento__gte=inicio,
            fecha_hora_evento__lt=fin,
        )
        .select_related('huellas_id_huella')
        .order_by('fecha_hora_evento', 'id_asistencia')
    )


def obtener_huella_activa(usuario):
    return (
        Huellas.objects
        .filter(
            usuarios_id_usuario=usuario,
            estado_huella=True,
        )
        .order_by('fecha_registro', 'id_huella')
        .first()
    )


def obtener_jornadas(
    usuario=None,
    fecha=None,
    fecha_inicio=None,
    fecha_fin=None,
    tipo_evento=None,
    estado=None,
    busqueda=None,
):
    registros = obtener_asistencias(
        usuario=usuario,
        fecha=fecha,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        busqueda=busqueda,
    )

    agrupadas = defaultdict(list)

    for registro in registros:
        trabajador = registro.huellas_id_huella.usuarios_id_usuario
        dia = timezone.localtime(registro.fecha_hora_evento).date()
        agrupadas[(trabajador.id_usuario, dia)].append(registro)

    jornadas = []

    for (_, dia), eventos in agrupadas.items():
        trabajador = eventos[0].huellas_id_huella.usuarios_id_usuario

        entradas = [
            evento for evento in eventos
            if evento.tipo_evento == 'ENTRADA'
        ]
        salidas = [
            evento for evento in eventos
            if evento.tipo_evento == 'SALIDA'
        ]

        entrada = entradas[0] if entradas else None
        salida = salidas[-1] if salidas else None

        if tipo_evento and not any(
            evento.tipo_evento == tipo_evento
            for evento in (entrada, salida) if evento
        ):
            continue

        if estado and not any(
            evento.estado_asistencia == estado
            for evento in (entrada, salida) if evento
        ):
            continue

        segundos = 0
        duracion = None

        if (
            entrada
            and salida
            and entrada.estado_asistencia != 'FALTA'
            and salida.fecha_hora_evento > entrada.fecha_hora_evento
        ):
            duracion = (
                salida.fecha_hora_evento - entrada.fecha_hora_evento
            )
            segundos = int(duracion.total_seconds())

        jornadas.append({
            'fecha': dia,
            'usuario': trabajador,
            'entrada': entrada,
            'salida': salida,
            'duracion': duracion,
            'segundos': segundos,
        })

    return sorted(
        jornadas,
        key=lambda jornada: (
            jornada['fecha'],
            jornada['usuario'].id_usuario,
        ),
        reverse=True,
    )


def _formatear_resumen(dias, total_segundos):
    return {
        'dias': dias,
        'total_segundos': total_segundos,
        'total_horas': round(total_segundos / 3600, 2),
        'total_formateado': (
            f'{total_segundos // 3600:02d}:'
            f'{(total_segundos % 3600) // 60:02d}'
        ),
        'dias_registrados': len(dias),
    }


def calcular_horas_trabajadas(
    usuario,
    fecha=None,
    fecha_inicio=None,
    fecha_fin=None,
):
    jornadas = obtener_jornadas(
        usuario=usuario,
        fecha=fecha,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
    )

    dias = []
    total_segundos = 0

    for jornada in jornadas:
        if not jornada['segundos']:
            continue

        segundos = jornada['segundos']
        total_segundos += segundos

        dias.append({
            'fecha': jornada['fecha'],
            'entrada': jornada['entrada'].fecha_hora_evento,
            'salida': jornada['salida'].fecha_hora_evento,
            'duracion': jornada['duracion'],
            'horas': round(segundos / 3600, 2),
        })

    return _formatear_resumen(dias, total_segundos)


def obtener_resumenes_horas(
    fecha=None,
    fecha_inicio=None,
    fecha_fin=None,
    busqueda=None,
):
    jornadas = obtener_jornadas(
        fecha=fecha,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        busqueda=busqueda,
    )

    resumenes = {}

    for jornada in jornadas:
        usuario = jornada['usuario']
        identificador = usuario.id_usuario

        if identificador not in resumenes:
            resumenes[identificador] = {
                'usuario': usuario,
                'total_segundos': 0,
                'dias_registrados': 0,
                'registros': 0,
            }

        resumen = resumenes[identificador]
        resumen['registros'] += 1

        if jornada['segundos']:
            resumen['total_segundos'] += jornada['segundos']
            resumen['dias_registrados'] += 1

    resultado = []

    for resumen in resumenes.values():
        usuario = resumen['usuario']
        total = resumen['total_segundos']

        resultado.append({
            'id_usuario': usuario.id_usuario,
            'dni': usuario.dni,
            'nombre': ' '.join(filter(None, [
                usuario.nombre,
                usuario.apellido_paterno,
                usuario.apellido_materno,
            ])),
            'rol': usuario.id_rol.nombre if usuario.id_rol else None,
            'total_segundos': total,
            'total_horas': round(total / 3600, 2),
            'total_formateado': (
                f'{total // 3600:02d}:'
                f'{(total % 3600) // 60:02d}'
            ),
            'dias_registrados': resumen['dias_registrados'],
            'jornadas_con_registros': resumen['registros'],
        })

    return sorted(resultado, key=lambda item: item['nombre'].lower())