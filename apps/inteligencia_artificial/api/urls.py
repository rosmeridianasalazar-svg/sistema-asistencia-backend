
from django.urls import path

from apps.inteligencia_artificial.api.views import (
    MiAnalisisAPIView,
    TrabajadoresAnalisisAPIView,
    TrabajadorAnalisisDetailAPIView,
)

urlpatterns = [
    path(
        'mi-analisis/',
        MiAnalisisAPIView.as_view(),
        name='mi-analisis',
    ),
    path(
        'trabajadores/',
        TrabajadoresAnalisisAPIView.as_view(),
        name='trabajadores-analisis',
    ),
    path(
        'trabajadores/<int:id_usuario>/',
        TrabajadorAnalisisDetailAPIView.as_view(),
        name='trabajador-analisis-detalle',
    ),
]
