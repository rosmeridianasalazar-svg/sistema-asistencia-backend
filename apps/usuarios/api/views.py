from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from rest_framework import generics, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.autenticacion.permissions import (
    EsAdministrador,
    EsAdministradorOPropietario,
)
from apps.usuarios.api.serializers import (
    UsuarioCreateSerializer,
    UsuarioSerializer,
    UsuarioUpdateSerializer,
)
from apps.usuarios.selectors.usuario_selectors import obtener_usuarios


class ConflictoEliminacion(APIException):
    status_code = 409
    default_detail = (
        "No se puede eliminar el usuario porque existe una "
        "relación que impide su eliminación."
    )
    default_code = 'conflicto_eliminacion'


class UsuarioListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [EsAdministrador]

    def get_queryset(self):
        return obtener_usuarios()

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return UsuarioCreateSerializer
        return UsuarioSerializer


class UsuarioDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    lookup_field = 'id_usuario'

    def get_queryset(self):
        return obtener_usuarios()

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [EsAdministradorOPropietario()]
        return [EsAdministrador()]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return UsuarioUpdateSerializer
        return UsuarioSerializer

    def perform_destroy(self, instance):
        try:
            with transaction.atomic():
                instance.delete()
        except IntegrityError:
            raise ConflictoEliminacion()


class CumpleanosUsuariosAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        usuarios = obtener_usuarios().filter(
            estado=True,
            fecha_nacimiento__isnull=False
        )
        datos = [
            {
                'id_usuario': u.id_usuario,
                'nombre': u.nombre,
                'apellido_paterno': u.apellido_paterno,
                'apellido_materno': u.apellido_materno,
                'fecha_nacimiento': u.fecha_nacimiento,
                'nombre_rol': u.id_rol.nombre if getattr(u, 'id_rol', None) else 'Colaborador',
            }
            for u in usuarios
        ]
        return Response(datos, status=status.HTTP_200_OK)


class MiPerfilAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _serializar_usuario(self, u):
        rol_obj = getattr(u, 'id_rol', None)
        return {
            'id_usuario': u.id_usuario,
            'dni': getattr(u, 'dni', ''),
            'nombre': getattr(u, 'nombre', ''),
            'apellido_paterno': getattr(u, 'apellido_paterno', ''),
            'apellido_materno': getattr(u, 'apellido_materno', ''),
            'correo': getattr(u, 'correo', ''),
            'telefono': getattr(u, 'telefono', ''),
            'fecha_nacimiento': str(u.fecha_nacimiento) if getattr(u, 'fecha_nacimiento', None) else None,
            'estado': getattr(u, 'estado', True),
            'id_rol': {
                'id_rol': rol_obj.id_rol,
                'nombre': rol_obj.nombre,
            } if rol_obj else None,
        }

    def get(self, request):
        return Response(self._serializar_usuario(request.user), status=status.HTTP_200_OK)

    def put(self, request):
        usuario = request.user
        correo = request.data.get('correo', '').strip().lower()
        telefono = request.data.get('telefono', '').strip()

        if not correo:
            return Response(
                {'detail': 'El correo electrónico es obligatorio.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existe_correo = (
            usuario.__class__.objects.filter(correo__iexact=correo)
            .exclude(pk=usuario.pk)
            .exists()
        )
        if existe_correo:
            return Response(
                {'detail': 'Este correo ya está registrado por otro usuario.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        usuario.correo = correo
        usuario.telefono = telefono or None
        usuario.save()

        return Response(
            {
                'detail': 'Perfil actualizado correctamente.',
                'usuario': self._serializar_usuario(usuario),
            },
            status=status.HTTP_200_OK,
        )


class CambiarPasswordPerfilAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        usuario = request.user
        password_actual = request.data.get('password_actual', '')
        password_nueva = request.data.get('password_nueva', '')

        if not password_actual or not password_nueva:
            return Response(
                {'detail': 'Debes ingresar tu contraseña actual y la nueva contraseña.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(password_nueva) < 6:
            return Response(
                {'detail': 'La nueva contraseña debe tener al menos 6 caracteres.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not check_password(password_actual, usuario.password):
            return Response(
                {'detail': 'La contraseña actual es incorrecta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if hasattr(usuario, 'set_password'):
            usuario.set_password(password_nueva)
        else:
            usuario.password = make_password(password_nueva)
        usuario.save()

        return Response(
            {'detail': 'Contraseña actualizada correctamente.'},
            status=status.HTTP_200_OK,
        )