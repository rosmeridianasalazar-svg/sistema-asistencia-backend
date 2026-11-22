from django.urls import path

from apps.huellas.api.views import (
    HuellaRegistroAPIView,
    HuellaUsuarioAPIView,
    HuellaDesactivarAPIView
)


urlpatterns = [

    # Registrar huella
    path(
        'registrar/',
        HuellaRegistroAPIView.as_view(),
        name='huella-registrar'
    ),

    # Consultar huellas de un usuario
    path(
        'usuario/<int:id_usuario>/',
        HuellaUsuarioAPIView.as_view(),
        name='huellas-usuario'
    ),

    # Desactivar huella
    path(
        '<int:id_huella>/desactivar/',
        HuellaDesactivarAPIView.as_view(),
        name='huella-desactivar'
    ),

]