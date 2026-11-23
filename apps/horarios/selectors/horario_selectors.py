from django.db.models import Q

from apps.horarios.models import AsignacionHorario
# consultaremos las asignaciones, las huellas activas
# y las marcaciones de cada trabajador.
def obtener_asignaciones_vigentes(fecha, usuario=None):
    queryset = AsignacionHorario.objects.filter(
        estado_asignacion=True,
        fecha_inicio__lte=fecha,
        asignaciondias__dia_semana=fecha.isoweekday(),
        horario_id_horario__estado_horario=True
    ).filter(
        Q(fecha_fin__isnull=True) |
        Q(fecha_fin__gte=fecha)
    ).select_related(
        'usuarios_id_usuario',
        'horario_id_horario'
    ).distinct()

    if usuario is not None:
        queryset = queryset.filter(usuarios_id_usuario=usuario)

    return queryset