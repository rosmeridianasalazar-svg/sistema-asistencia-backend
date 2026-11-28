from django.conf import settings
from django.core import signing
from django.http import HttpResponse
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, IsAdminUser

from apps.usuarios.models import Usuarios
from apps.respaldos.api.serializers import ConfirmarEliminacionSerializer
from apps.respaldos.services.respaldo_service import (
    obtener_datos_respaldo,
    generar_hash_respaldo
)
from apps.respaldos.services.pdf_service import generar_pdf
from apps.respaldos.services.excel_service import generar_excel
from apps.respaldos.services.eliminacion_service import eliminar_usuario_completo


TOKEN_SALT = 'respaldos.eliminacion'
TOKEN_MAX_AGE = 15 * 60


class DescargarRespaldoAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request, id_usuario, formato):

        if formato not in ('pdf', 'excel'):
            return Response(
                {'detail': 'Formato no válido. Utiliza pdf o excel.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            usuario = Usuarios.objects.get(id_usuario=id_usuario)
        except Usuarios.DoesNotExist:
            return Response(
                {'detail': 'El usuario no existe.'},
                status=status.HTTP_404_NOT_FOUND
            )

        datos = obtener_datos_respaldo(id_usuario)

        if formato == 'pdf':
            archivo = generar_pdf(datos)
            content_type = 'application/pdf'
            extension = 'pdf'
        else:
            archivo = generar_excel(datos)
            content_type = (
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            )
            extension = 'xlsx'

        token = signing.dumps(
            {
                'id_usuario': id_usuario,
                'hash': generar_hash_respaldo(id_usuario)
            },
            salt=TOKEN_SALT
        )

        response = HttpResponse(
            archivo.getvalue(),
            content_type=content_type
        )

        response['Content-Disposition'] = (
            f'attachment; filename="respaldo_usuario_{id_usuario}.{extension}"'
        )

        response['X-Respaldo-Token'] = token

        return response
    
class EliminarUsuarioConRespaldoAPIView(APIView):

    permission_classes = [IsAuthenticated, IsAdminUser]

    def delete(self, request, id_usuario):
        serializer = ConfirmarEliminacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data.get('token')

        try:
            payload = signing.loads(
                token,
                salt=TOKEN_SALT,
                max_age=TOKEN_MAX_AGE
            )
        except signing.SignatureExpired:
            return Response(
                {'detail': 'El token de respaldo ha expirado. Descarga el respaldo nuevamente.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except signing.BadSignature:
            return Response(
                {'detail': 'Token de respaldo inválido.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if payload.get('id_usuario') != id_usuario:
            return Response(
                {'detail': 'El token no corresponde al usuario indicado.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if payload.get('hash') != generar_hash_respaldo(id_usuario):
            return Response(
                {'detail': 'Los datos del usuario cambiaron después de generar el respaldo.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            usuario = Usuarios.objects.get(id_usuario=id_usuario)
        except Usuarios.DoesNotExist:
            return Response(
                {'detail': 'El usuario no existe.'},
                status=status.HTTP_404_NOT_FOUND
            )

        eliminar_usuario_completo(id_usuario)

        return Response(
            {'detail': 'Usuario eliminado correctamente tras verificar el respaldo.'},
            status=status.HTTP_200_OK
        )
