from django.urls import path

from apps.huellas.api.views import (
    HuellaUsuariosAPIView,
    HuellaRegistroAPIView,
    HuellaUsuarioAPIView,
    HuellaEditarAPIView,
    HuellaDesactivarAPIView,
)


urlpatterns = [

    # Listar usuarios activos y cantidad de huellas
    path(
        'usuarios/',
        HuellaUsuariosAPIView.as_view(),
        name='huella-usuarios'
    ),

    # Registrar huella
    path(
        'registrar/',
        HuellaRegistroAPIView.as_view(),
        name='huella-registrar'
    ),

    # Consultar todas las huellas de un usuario
    path(
        'usuario/<int:id_usuario>/',
        HuellaUsuarioAPIView.as_view(),
        name='huellas-usuario'
    ),

    # Reemplazar una huella existente
    path(
        '<int:id_huella>/editar/',
        HuellaEditarAPIView.as_view(),
        name='huella-editar'
    ),

    # Eliminar del sensor y desactivar en Supabase
    path(
        '<int:id_huella>/desactivar/',
        HuellaDesactivarAPIView.as_view(),
        name='huella-desactivar'
    ),

]