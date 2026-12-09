from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, NotFound

from apps.sustentaciones.models import Sustentaciones
from apps.sustentaciones.api.serializers import (
    FaltaSerializer,
    RegistrarSustentacionSerializer,
    SustentacionSerializer,
    VerificarSustentacionSerializer,
)
from apps.sustentaciones.services.sustentacion_service import (
    obtener_faltas,
    verificar_sustentacion,
)
from apps.usuarios.models import Usuarios

from apps.sustentaciones.api.serializers import (
    EditarSustentacionSerializer,
)

from apps.sustentaciones.services.sustentacion_service import (
    editar_sustentacion,
    eliminar_sustentacion,
)

def obtener_rol(usuario):
    return getattr(getattr(usuario, 'id_rol', None), 'nombre', '')


def validar_rol(usuario):
    if obtener_rol(usuario) not in [
        'Administrador', 'Empleado', 'Practicante'
    ]:
        raise PermissionDenied('No tienes permiso para esta operación.')


class FaltaListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validar_rol(request.user)

        rol = obtener_rol(request.user)
        usuario = request.user

        # El administrador puede consultar las faltas de un trabajador.
        if rol == 'Administrador' and request.query_params.get('usuario_id'):
            usuario = Usuarios.objects.filter(
                id_usuario=request.query_params.get('usuario_id')
            ).first()

            if usuario is None:
                raise NotFound('El trabajador no existe.')

        elif rol == 'Administrador':
            usuario = None

        faltas = obtener_faltas(usuario)

        serializer = FaltaSerializer(faltas, many=True)

        return Response(serializer.data)


class SustentacionListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validar_rol(request.user)

        queryset = Sustentaciones.objects.select_related(
            'usuarios_id_usuario',
            'asistencias_id_asistencia'
        )

        # Empleados y practicantes solo consultan sus registros.
        if obtener_rol(request.user) != 'Administrador':
            queryset = queryset.filter(
                usuarios_id_usuario=request.user
            )

        queryset = queryset.order_by('-fecha_sustentacion')

        serializer = SustentacionSerializer(queryset, many=True)

        return Response(serializer.data)

    def post(self, request):
        validar_rol(request.user)

        serializer = RegistrarSustentacionSerializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)
        sustentacion = serializer.save()

        respuesta = SustentacionSerializer(sustentacion)

        return Response(
            respuesta.data,
            status=status.HTTP_201_CREATED
        )


class VerificarSustentacionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if obtener_rol(request.user) != 'Administrador':
            raise PermissionDenied(
                'Solo el administrador puede revisar sustentaciones.'
            )

        serializer = VerificarSustentacionSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            sustentacion = verificar_sustentacion(
                id_sustentacion=pk,
                nuevo_estado=serializer.validated_data[
                    'estado_sustentacion'
                ]
            )

        except DjangoValidationError as error:
            return Response(
                {'detail': error.messages},
                status=status.HTTP_400_BAD_REQUEST
            )

        respuesta = SustentacionSerializer(sustentacion)

        return Response(respuesta.data)
class SustentacionDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if obtener_rol(request.user) != 'Administrador':
            raise PermissionDenied(
                'Solo el administrador puede editar sustentaciones.'
            )

        sustentacion = Sustentaciones.objects.filter(
            id_sustentacion=pk
        ).first()

        if sustentacion is None:
            raise NotFound('La sustentación no existe.')

        serializer = EditarSustentacionSerializer(
            sustentacion,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)

        try:
            sustentacion = editar_sustentacion(
                pk,
                serializer.validated_data
            )
        except DjangoValidationError as error:
            return Response(
                {'detail': error.messages},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(SustentacionSerializer(sustentacion).data)

    def delete(self, request, pk):
        if obtener_rol(request.user) != 'Administrador':
            raise PermissionDenied(
                'Solo el administrador puede eliminar sustentaciones.'
            )

        try:
            eliminar_sustentacion(pk)
        except DjangoValidationError as error:
            return Response(
                {'detail': error.messages},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(status=status.HTTP_204_NO_CONTENT)