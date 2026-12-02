import hashlib
import json

from apps.usuarios.models import Usuarios
from apps.huellas.models import Huellas
from apps.asistencias.models import Asistencias
from apps.horarios.models import (
    Horario,
    AsignacionHorario,
    AsignacionDias
)
from apps.sustentaciones.models import Sustentaciones
from apps.notificaciones.services.models import Notificaciones

from apps.respaldos.services.calculo_horas import calcular_jornadas


def _obtener_consultas_usuario(id_usuario):

    usuario = Usuarios.objects.filter(
        id_usuario=id_usuario
    ).select_related('id_rol').first()

    if not usuario:
        return None

    huellas = Huellas.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).order_by('id_huella')

    asistencias = Asistencias.objects.filter(
        huellas_id_huella__usuarios_id_usuario_id=id_usuario
    ).select_related(
        'huellas_id_huella'
    ).order_by(
        'fecha_hora_evento',
        'id_asistencia'
    )

    asignaciones = AsignacionHorario.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).select_related(
        'horario_id_horario'
    ).order_by(
        'fecha_inicio',
        'id_asignacion'
    )

    sustentaciones = Sustentaciones.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).order_by(
        'fecha_sustentacion',
        'id_sustentacion'
    )

    notificaciones = Notificaciones.objects.filter(
        usuarios_id_usuario_id=id_usuario
    ).order_by('id_notificacion')

    return {
        'usuario': usuario,
        'huellas': huellas,
        'asistencias': asistencias,
        'asignaciones': asignaciones,
        'sustentaciones': sustentaciones,
        'notificaciones': notificaciones
    }


def obtener_datos_respaldo(id_usuario):

    consultas = _obtener_consultas_usuario(id_usuario)

    if not consultas:
        return None

    usuario = consultas['usuario']
    huellas = consultas['huellas']
    asistencias = consultas['asistencias']
    asignaciones = consultas['asignaciones']
    sustentaciones = consultas['sustentaciones']
    notificaciones = consultas['notificaciones']

    # Información del usuario.
    datos_usuario = {
        'id_usuario': usuario.id_usuario,
        'dni': usuario.dni,
        'nombre': usuario.nombre,
        'apellido_paterno': usuario.apellido_paterno,
        'apellido_materno': usuario.apellido_materno,
        'nombre_completo': (
            f'{usuario.nombre} '
            f'{usuario.apellido_paterno} '
            f'{usuario.apellido_materno}'
        ).strip(),
        'telefono': usuario.telefono,
        'correo': usuario.correo,
        'rol': str(usuario.id_rol),
        'estado': usuario.estado
    }

    # Huellas registradas.
    datos_huellas = [
        {
            'id_huella': h.id_huella,
            'id_sensor': h.huella_id_sensor,
            'mano': h.mano,
            'dedo': h.dedo,
            'estado': h.estado_huella,
            'fecha_registro': h.fecha_registro
        }
        for h in huellas
    ]

    # Marcaciones de asistencia.
    datos_asistencias = [
        {
            'id_asistencia': a.id_asistencia,
            'fecha_hora': a.fecha_hora_evento,
            'fecha_recepcion': a.fecha_hora_recepcion,
            'tipo': a.tipo_evento,
            'confianza': a.confianza,
            'estado': a.estado_asistencia,
            'id_huella': a.huellas_id_huella_id,
            'id_sensor': a.huellas_id_huella.huella_id_sensor,
            'mano': a.huellas_id_huella.mano,
            'dedo': a.huellas_id_huella.dedo
        }
        for a in asistencias
    ]

    # Cálculo de jornadas usando objetos del modelo.
    calculo = calcular_jornadas(list(asistencias))

    # Horarios asignados y días correspondientes.
    datos_horarios = []

    for asignacion in asignaciones:

        horario = asignacion.horario_id_horario

        dias = AsignacionDias.objects.filter(
            asignacion_horario_id_asignacion_id=(
                asignacion.id_asignacion
            )
        ).order_by('id_dias')

        datos_horarios.append({
            'nombre': horario.nombre,
            'hora_entrada': horario.hora_entrada,
            'hora_salida': horario.hora_salida,
            'tolerancia_min': horario.tolerancia_min,
            'fecha_inicio': asignacion.fecha_inicio,
            'fecha_fin': asignacion.fecha_fin,
            'estado': asignacion.estado_asignacion,
            'dias': [
                d.dia_semana for d in dias
            ]
        })

    # Sustentaciones.
    datos_sustentaciones = [
        {
            'id_sustentacion': s.id_sustentacion,
            'fecha': s.fecha_sustentacion,
            'titulo': s.titulo,
            'descripcion': s.descripcion,
            'estado': s.estado_sustentacion,
            'asistencia_id': s.asistencias_id_asistencia_id
        }
        for s in sustentaciones
    ]

    # Notificaciones.
    datos_notificaciones = [
        {
            'id_notificacion': n.id_notificacion,
            'tipo': n.tipo,
            'mensaje': n.mensaje,
            'estado': n.estado_notificacion
        }
        for n in notificaciones
    ]

    # Resumen general.
    resumen = {
        'total_huellas': len(datos_huellas),
        'total_asistencias': len(datos_asistencias),
        'total_entradas': sum(
            a['tipo'] == 'ENTRADA'
            for a in datos_asistencias
        ),
        'total_salidas': sum(
            a['tipo'] == 'SALIDA'
            for a in datos_asistencias
        ),
        'dias_trabajados': calculo['dias_completos'],
        'total_horas': calculo['total_horas'],
        'jornadas_incompletas': calculo['jornadas_incompletas'],
        'total_sustentaciones': len(datos_sustentaciones),
        'total_notificaciones': len(datos_notificaciones)
    }

    return {
        'usuario': datos_usuario,
        'resumen': resumen,
        'huellas': datos_huellas,
        'marcaciones': datos_asistencias,
        'jornadas': calculo['jornadas'],
        'horarios': datos_horarios,
        'sustentaciones': datos_sustentaciones,
        'notificaciones': datos_notificaciones
    }


def generar_hash_respaldo(id_usuario):
    """
    Genera un hash de los registros relacionados con el usuario.
    No incluye contraseñas ni otros datos de autenticación.
    """

    consultas = _obtener_consultas_usuario(id_usuario)

    if not consultas:
        return None

    usuario = consultas['usuario']
    huellas = consultas['huellas']
    asistencias = consultas['asistencias']
    asignaciones = consultas['asignaciones']
    sustentaciones = consultas['sustentaciones']
    notificaciones = consultas['notificaciones']

    ids_asignaciones = list(
        asignaciones.values_list(
            'id_asignacion',
            flat=True
        )
    )

    ids_horarios = list(
        asignaciones.values_list(
            'horario_id_horario_id',
            flat=True
        )
    )

    datos = {
        'usuario': {
            'id_usuario': usuario.id_usuario,
            'id_rol': usuario.id_rol_id,
            'dni': usuario.dni,
            'nombre': usuario.nombre,
            'apellido_paterno': usuario.apellido_paterno,
            'apellido_materno': usuario.apellido_materno,
            'telefono': usuario.telefono,
            'correo': usuario.correo,
            'fecha_nacimiento': usuario.fecha_nacimiento,
            'estado': usuario.estado
        },

        'huellas': list(
            huellas.values().order_by('id_huella')
        ),

        'asistencias': list(
            asistencias.values().order_by('id_asistencia')
        ),

        'asignaciones': list(
            asignaciones.values().order_by('id_asignacion')
        ),

        'dias_asignados': list(
            AsignacionDias.objects.filter(
                asignacion_horario_id_asignacion_id__in=ids_asignaciones
            ).order_by('id_dias').values()
        ),

        'horarios': list(
            Horario.objects.filter(
                id_horario__in=ids_horarios
            ).order_by('id_horario').values()
        ),

        'sustentaciones': list(
            sustentaciones.values().order_by('id_sustentacion')
        ),

        'notificaciones': list(
            notificaciones.values().order_by('id_notificacion')
        )
    }

    contenido = json.dumps(
        datos,
        default=str,
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        contenido.encode('utf-8')
    ).hexdigest()