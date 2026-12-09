from django.urls import path

from apps.sustentaciones.api.views import (
    FaltaListAPIView,
    SustentacionListCreateAPIView,
    VerificarSustentacionAPIView,
    SustentacionDetailAPIView,
)

urlpatterns = [
    path('faltas/', FaltaListAPIView.as_view(), name='sustentacion-faltas'),

    path('', SustentacionListCreateAPIView.as_view(), name='sustentacion-listar-crear'),

    path(
        '<int:pk>/verificar/',
        VerificarSustentacionAPIView.as_view(),
        name='sustentacion-verificar'
    ),

    path(
        '<int:pk>/',
        SustentacionDetailAPIView.as_view(),
        name='sustentacion-detalle'
    ),
]