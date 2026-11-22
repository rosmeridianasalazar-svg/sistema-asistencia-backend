from django.urls import path

from apps.usuarios.api.views import (
    UsuarioListCreateAPIView,
    UsuarioDetailAPIView,
    CumpleanosUsuariosAPIView,
    MiPerfilAPIView,
    CambiarPasswordPerfilAPIView,
)

urlpatterns = [

    path('mi-perfil/', MiPerfilAPIView.as_view(), name='usuarios-mi-perfil'),
    path('cambiar-password/', CambiarPasswordPerfilAPIView.as_view(), name='usuarios-cambiar-password'),
    path(
        '',
        UsuarioListCreateAPIView.as_view(),
        name='usuarios-list-create'
    ),

    path(
        'cumpleanos/',
        CumpleanosUsuariosAPIView.as_view(),
        name='usuarios-cumpleanos'
    ),

    path(
        '<int:id_usuario>/',
        UsuarioDetailAPIView.as_view(),
        name='usuarios-detail'
    ),
]