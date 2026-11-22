from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from apps.huellas.api.serializers import (
    HuellaRegistroSerializer,
    HuellaDetalleSerializer,
)
from apps.huellas.selectors.huella_selectors import obtener_huellas_usuario
from apps.huellas.services.huella_services import (
    registrar_huella,
    desactivar_huella,
)
from apps.dispositivo.services.huella_device_service import (
    registrar_huella_en_dispositivo,
    eliminar_huella_en_dispositivo,
)


class HuellaRegistroAPIView(APIView):

    permission_classes = [IsAuthenticated]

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
                    'datos': HuellaDetalleSerializer(huella).data
                },
                status=status.HTTP_201_CREATED
            )

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo registrar la huella.',
                    'errores': error.messages
                },
                status=status.HTTP_400_BAD_REQUEST
            )


class HuellaUsuarioAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, id_usuario):

        huellas = obtener_huellas_usuario(id_usuario)

        serializer = HuellaDetalleSerializer(
            huellas,
            many=True
        )

        return Response(
            {
                'resultados': len(serializer.data),
                'datos': serializer.data
            },
            status=status.HTTP_200_OK
        )


class HuellaDesactivarAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def delete(self, request, id_huella):

        try:
            huella = desactivar_huella(
                id_huella=id_huella,
                eliminar_en_sensor=eliminar_huella_en_dispositivo
            )

            return Response(
                {
                    'mensaje': 'Huella desactivada correctamente.',
                    'datos': HuellaDetalleSerializer(huella).data
                },
                status=status.HTTP_200_OK
            )

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo desactivar la huella.',
                    'errores': error.messages
                },
                status=status.HTTP_400_BAD_REQUEST
            )