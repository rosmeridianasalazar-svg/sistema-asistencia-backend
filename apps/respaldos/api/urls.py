from django.urls import path

from apps.respaldos.api.views import (
    DescargarRespaldoAPIView,
    EliminarUsuarioConRespaldoAPIView
)

urlpatterns = [
    path(
        'usuarios/<int:id_usuario>/eliminar/',
        EliminarUsuarioConRespaldoAPIView.as_view(),
        name='eliminar-con-respaldo',
    ),
    path(
        'usuarios/<int:id_usuario>/<str:formato>/',
        DescargarRespaldoAPIView.as_view(),
        name='descargar-respaldo',
    ),
]