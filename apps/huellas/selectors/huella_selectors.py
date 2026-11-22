from apps.huellas.models import Huellas


def obtener_huellas_usuario(usuario):
    return (
        Huellas.objects
        .filter(usuarios_id_usuario=usuario)
        .order_by('-fecha_registro')
    )


def obtener_huellas_activas(usuario=None):
    queryset = (
        Huellas.objects
        .filter(estado_huella=True)
        .select_related('usuarios_id_usuario')
    )

    if usuario is not None:
        queryset = queryset.filter(usuarios_id_usuario=usuario)

    return queryset.order_by('-fecha_registro')


def obtener_huella_por_id(id_huella):
    return (
        Huellas.objects
        .select_related('usuarios_id_usuario')
        .filter(id_huella=id_huella)
        .first()
    )


def obtener_id_sensor_disponible():
    ids_ocupados = set(
        Huellas.objects
        .filter(estado_huella=True)
        .values_list('huella_id_sensor', flat=True)
    )

    return next(
        (i for i in range(2, 128) if i not in ids_ocupados),
        None
    )