from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from apps.autenticacion.permissions import EsAdministrador
from apps.usuarios.models import Usuarios

from apps.huellas.api.serializers import (
    HuellaRegistroSerializer,
    HuellaActualizarSerializer,
    HuellaDetalleSerializer,
)

from apps.huellas.selectors.huella_selectors import (
    obtener_usuarios_con_huellas,
    obtener_huellas_usuario,
)

from apps.huellas.services.huella_services import (
    registrar_huella,
    reemplazar_huella,
    desactivar_huella,
)

from apps.dispositivo.services.huella_device_service import (
    registrar_huella_en_dispositivo,
    eliminar_huella_en_dispositivo,
)
from apps.huellas.models import Huellas

class HuellaUsuariosAPIView(APIView):

    permission_classes = [IsAuthenticated, EsAdministrador]

    def get(self, request):

        usuarios = obtener_usuarios_con_huellas()

        datos = [
            {
                'id_usuario': usuario.id_usuario,
                'dni': usuario.dni,
                'nombre': usuario.nombre,
                'apellido_paterno': usuario.apellido_paterno,
                'apellido_materno': usuario.apellido_materno,
                'rol': (
                    usuario.id_rol.nombre
                    if usuario.id_rol else None
                ),
                'total_huellas': usuario.total_huellas,
            }
            for usuario in usuarios
        ]

        return Response(
            {
                'resultados': len(datos),
                'datos': datos,
            },
            status=status.HTTP_200_OK
        )


class HuellaRegistroAPIView(APIView):

    permission_classes = [IsAuthenticated, EsAdministrador]

    def post(self, request):

        serializer = HuellaRegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        datos = serializer.validated_data

        try:
            huella = registrar_huella(
                usuario=datos['usuarios_id_usuario'],
                mano=datos['mano'],
                dedo=datos['dedo'],
                registrar_en_sensor=registrar_huella_en_dispositivo,
                eliminar_en_sensor=eliminar_huella_en_dispositivo,
            )

            return Response(
                {
                    'mensaje': 'Huella registrada correctamente.',
                    'datos': HuellaDetalleSerializer(huella).data,
                },
                status=status.HTTP_201_CREATED
            )

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo registrar la huella.',
                    'errores': error.messages,
                },
                status=status.HTTP_400_BAD_REQUEST
            )


class HuellaUsuarioAPIView(APIView):

    permission_classes = [IsAuthenticated, EsAdministrador]

    def get(self, request, id_usuario):

        usuario = get_object_or_404(
            Usuarios,
            id_usuario=id_usuario
        )

        huellas = obtener_huellas_usuario(usuario)

        serializer = HuellaDetalleSerializer(
            huellas,
            many=True
        )

        return Response(
            {
                'resultados': len(serializer.data),
                'datos': serializer.data,
            },
            status=status.HTTP_200_OK
        )


class HuellaEditarAPIView(APIView):

    permission_classes = [IsAuthenticated, EsAdministrador]

    def patch(self, request, id_huella):
        return self.actualizar(request, id_huella)

    def put(self, request, id_huella):
        return self.actualizar(request, id_huella)

    def actualizar(self, request, id_huella):

        serializer = HuellaActualizarSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        huella = (
            Huellas.objects
            .filter(
                id_huella=id_huella,
                estado_huella=True
            )
            .select_related('usuarios_id_usuario')
            .first()
        )

        if huella is None:
            return Response(
                {
                    'mensaje': 'La huella no existe o está desactivada.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        datos = serializer.validated_data

        usuario = datos.get(
            'usuarios_id_usuario',
            huella.usuarios_id_usuario
        )

        mano = datos.get('mano', huella.mano)
        dedo = datos.get('dedo', huella.dedo)

        try:
            nueva = reemplazar_huella(
                id_huella=id_huella,
                usuario=usuario,
                mano=mano,
                dedo=dedo,
                registrar_en_sensor=registrar_huella_en_dispositivo,
                eliminar_en_sensor=eliminar_huella_en_dispositivo,
            )

            return Response(
                {
                    'mensaje': 'Huella reemplazada correctamente.',
                    'datos': HuellaDetalleSerializer(nueva).data,
                },
                status=status.HTTP_200_OK
            )

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo reemplazar la huella.',
                    'errores': error.messages,
                },
                status=status.HTTP_400_BAD_REQUEST
            )


class HuellaDesactivarAPIView(APIView):

    permission_classes = [IsAuthenticated, EsAdministrador]

    def delete(self, request, id_huella):

        try:
            huella = desactivar_huella(
                id_huella=id_huella,
                eliminar_en_sensor=eliminar_huella_en_dispositivo,
            )

            return Response(
                {
                    'mensaje': 'Huella desactivada correctamente.',
                    'datos': HuellaDetalleSerializer(huella).data,
                },
                status=status.HTTP_200_OK
            )

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo desactivar la huella.',
                    'errores': error.messages,
                },
                status=status.HTTP_400_BAD_REQUEST
            )