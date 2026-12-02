from django.urls import path

from apps.constancias.api.views import (
    PracticantesAPIView,
    DatosPracticanteAPIView,
    GenerarConstanciaAPIView
)

urlpatterns = [
    path('practicantes/', PracticantesAPIView.as_view()),
    path('practicantes/<int:id_usuario>/datos/', DatosPracticanteAPIView.as_view()),
    path('generar/', GenerarConstanciaAPIView.as_view()),
]