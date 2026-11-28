from apps.usuarios.models import Usuarios
from apps.huellas.models import Huellas
from apps.asistencias.models import Asistencias
from apps.horarios.models import AsignacionHorario, AsignacionDias

from apps.respaldos.services.calculo_horas import calcular_jornadas

import hashlib
import json

from apps.sustentaciones.models import Sustentaciones
from apps.notificaciones.services.models import Notificaciones

def generar_hash_respaldo(id_usuario):

    usuario = Usuarios.objects.get(id_usuario=id_usuario)

    datos = {
        'usuario': {
            'id': usuario.id_usuario,
            'dni': usuario.dni,
            'correo': usuario.correo,
            'nombre': usuario.nombre,
            'apellido_paterno': usuario.apellido_paterno,
            'apellido_materno': usuario.apellido_materno,
        },
        'huellas': list(
            Huellas.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).order_by('id_huella').values(
                'id_huella',
                'huella_id_sensor',
                'mano',
                'dedo',
                'estado_huella',
                'fecha_registro'
            )
        ),
        'dias_asignados': list(
            AsignacionDias.objects.filter(
                asignacion_horario_id_asignacion__usuarios_id_usuario_id=id_usuario
            ).order_by('id_dias').values(
                'id_dias',
                'asignacion_horario_id_asignacion_id',
                'dia_semana'
            )
        ),
        'asistencias': list(
            Asistencias.objects.filter(
                huellas_id_huella__usuarios_id_usuario_id=id_usuario
            ).order_by('id_asistencia').values(
                'id_asistencia',
                'fecha_hora_evento',
                'fecha_hora_recepcion',
                'tipo_evento',
                'confianza',
                'estado_asistencia',
                'huellas_id_huella_id'
            )
        ),
        'asignaciones': list(
            AsignacionHorario.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).order_by('id_asignacion').values(
                'id_asignacion',
                'horario_id_horario_id',
                'fecha_inicio',
                'fecha_fin',
                'estado_asignacion'
            )
        ),
        'sustentaciones': list(
            Sustentaciones.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).order_by('id_sustentacion').values(
                'id_sustentacion',
                'fecha_sustentacion',
                'titulo',
                'descripcion',
                'estado_sustentacion',
                'asistencias_id_asistencia_id'
            )
        ),
        'notificaciones': list(
            Notificaciones.objects.filter(
                usuarios_id_usuario_id=id_usuario
            ).order_by('id_notificacion').values(
                'id_notificacion',
                'tipo',
                'mensaje',
                'estado_notificacion'
            )
        )
    }

    contenido = json.dumps(
        datos,
        sort_keys=True,
        default=str,
        ensure_ascii=False
    )

    return hashlib.sha256(
        contenido.encode('utf-8')
    ).hexdigest()



def obtener_datos_respaldo(id_usuario):

    usuario = Usuarios.objects.select_related(
        'id_rol'
    ).get(id_usuario=id_usuario)

    huellas = list(
        Huellas.objects.filter(
            usuarios_id_usuario_id=id_usuario
        )
    )

    asistencias = list(
        Asistencias.objects.filter(
            huellas_id_huella__usuarios_id_usuario_id=id_usuario
        ).select_related(
            'huellas_id_huella'
        ).order_by(
            'fecha_hora_evento',
            'id_asistencia'
        )
    )

    asignaciones = list(
        AsignacionHorario.objects.filter(
            usuarios_id_usuario_id=id_usuario
        ).select_related(
            'horario_id_horario'
        )
    )

    ids_asignaciones = [
        a.id_asignacion for a in asignaciones
    ]

    dias = list(
        AsignacionDias.objects.filter(
            asignacion_horario_id_asignacion_id__in=ids_asignaciones
        )
    )

    calculo = calcular_jornadas(asistencias)

    marcaciones = []

    for asistencia in asistencias:

        huella = asistencia.huellas_id_huella

        marcaciones.append({
            'id': asistencia.id_asistencia,
            'fecha_hora': asistencia.fecha_hora_evento,
            'tipo': asistencia.tipo_evento,
            'estado': asistencia.estado_asistencia,
            'confianza': asistencia.confianza,
            'huella_id': huella.id_huella,
            'sensor': huella.huella_id_sensor,
            'mano': huella.mano,
            'dedo': huella.dedo
        })

    horarios = []

    for asignacion in asignaciones:

        horario = asignacion.horario_id_horario

        dias_asignados = [
            d.dia_semana
            for d in dias
            if d.asignacion_horario_id_asignacion_id
            == asignacion.id_asignacion
        ]

        horarios.append({
            'nombre': horario.nombre,
            'hora_entrada': horario.hora_entrada,
            'hora_salida': horario.hora_salida,
            'tolerancia': horario.tolerancia_min,
            'fecha_inicio': asignacion.fecha_inicio,
            'fecha_fin': asignacion.fecha_fin,
            'estado': asignacion.estado_asignacion,
            'dias': dias_asignados
        })

    return {
        'usuario': {
            'id': usuario.id_usuario,
            'dni': usuario.dni,
            'nombre': usuario.get_full_name(),
            'correo': usuario.correo,
            'telefono': usuario.telefono,
            'rol': usuario.id_rol.nombre
        },

        'marcaciones': marcaciones,

        'jornadas': calculo['jornadas'],

        'horarios': horarios,

        'resumen': {
            'total_asistencias': len(asistencias),
            'entradas': sum(
                a.tipo_evento == 'ENTRADA'
                for a in asistencias
            ),
            'salidas': sum(
                a.tipo_evento == 'SALIDA'
                for a in asistencias
            ),
            'dias_trabajados': calculo['dias_completos'],
            'total_horas': calculo['total_horas'],
            'jornadas_incompletas': calculo['jornadas_incompletas'],
            'total_huellas': len(huellas)
        }
    }