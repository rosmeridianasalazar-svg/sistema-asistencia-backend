from django.urls import path

from apps.constancias.api.views import (
    PracticantesAPIView,
    DatosPracticanteAPIView,
    GenerarConstanciaAPIView,
    TrabajadoresAPIView,
    GenerarCertificadoTrabajoAPIView,
)

urlpatterns = [
    path('practicantes/', PracticantesAPIView.as_view()),
    path('practicantes/<int:id_usuario>/datos/', DatosPracticanteAPIView.as_view()),
    path('generar/', GenerarConstanciaAPIView.as_view()),
    path('certificados/trabajadores/', TrabajadoresAPIView.as_view(), name='lista-trabajadores'),
    path('certificados/generar/', GenerarCertificadoTrabajoAPIView.as_view(), name='generar-certificado-trabajo'),
]