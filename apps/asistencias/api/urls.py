from django.urls import path

from apps.asistencias.api.views import (
    MarcacionDispositivoAPIView,
    AsistenciaListAPIView,
    AsistenciaDetailAPIView,
    AsistenciaResumenAPIView,
    AsistenciaUsuariosAPIView,
    JornadaCrearAPIView,
    JornadaDetalleAPIView,
    ProcesarJornadasCronAPIView,

)

urlpatterns = [
    path(
        '',
        AsistenciaListAPIView.as_view(),
        name='asistencia-listar',
    ),
    path(
        'marcar/',
        MarcacionDispositivoAPIView.as_view(),
        name='asistencia-marcar',
    ),
    path(
        'usuarios/',
        AsistenciaUsuariosAPIView.as_view(),
        name='asistencia-usuarios',
    ),
    path(
        'resumen/',
        AsistenciaResumenAPIView.as_view(),
        name='asistencia-resumen',
    ),
    path(
        'jornadas/',
        JornadaCrearAPIView.as_view(),
        name='jornada-crear',
    ),
    path(
        'jornadas/<int:usuario_id>/<str:fecha>/',
        JornadaDetalleAPIView.as_view(),
        name='jornada-detalle',
    ),
    path(
        '<int:pk>/',
        AsistenciaDetailAPIView.as_view(),
        name='asistencia-detalle',
    ),
    path(
    'procesar-automaticas/',
    ProcesarJornadasCronAPIView.as_view(),
    name='procesar-automaticas',
),
]