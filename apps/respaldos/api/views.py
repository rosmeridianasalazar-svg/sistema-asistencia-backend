from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status

from apps.usuarios.models import Usuarios

from apps.respaldos.api.serializers import ConfirmarEliminacionSerializer

from apps.respaldos.services.respaldo_service import (
    obtener_datos_respaldo,
    generar_hash_respaldo
)

from apps.respaldos.services.pdf_service import generar_pdf
from apps.respaldos.services.excel_service import generar_excel
from apps.respaldos.services.eliminacion_service import eliminar_usuario_completo

from apps.dispositivo.services.huella_device_service import (
    eliminar_huella_en_dispositivo
)
from apps.asistencias.models import Asistencias


TOKEN_SALT = 'respaldos.eliminacion'
TOKEN_MAX_AGE = 15 * 60

ADMIN_PROTEGIDO_ID = getattr(
    settings,
    'RESPALDO_ADMIN_PROTEGIDO_ID',
    1
)


class DescargarRespaldoAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request, id_usuario, formato):

        if id_usuario == ADMIN_PROTEGIDO_ID:
            return Response(
                {'detail': 'No se puede generar un respaldo para el administrador principal.'},
                status=status.HTTP_403_FORBIDDEN
            )

        if formato not in ['pdf', 'excel']:
            return Response(
                {'detail': 'Formato de respaldo no válido.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        usuario = Usuarios.objects.filter(
            id_usuario=id_usuario
        ).first()

        if not usuario:
            return Response(
                {'detail': 'El usuario no existe.'},
                status=status.HTTP_404_NOT_FOUND
            )

        hash_inicial = generar_hash_respaldo(id_usuario)

        if not hash_inicial:
            return Response(
                {'detail': 'No se pudo generar el respaldo del usuario.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        datos = obtener_datos_respaldo(id_usuario)

        if formato == 'pdf':
            archivo = generar_pdf(datos)
            nombre_archivo = f'respaldo_usuario_{id_usuario}.pdf'
            content_type = 'application/pdf'

        else:
            archivo = generar_excel(datos)
            nombre_archivo = f'respaldo_usuario_{id_usuario}.xlsx'
            content_type = (
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            )

        hash_final = generar_hash_respaldo(id_usuario)

        if hash_inicial != hash_final:
            return Response(
                {
                    'detail': (
                        'Los datos del usuario cambiaron durante la '
                        'generación del respaldo. Intenta nuevamente.'
                    )
                },
                status=status.HTTP_409_CONFLICT
            )

        token = signing.dumps(
            {
                'id_usuario': id_usuario,
                'hash': hash_final
            },
            salt=TOKEN_SALT
        )

        response = HttpResponse(
            archivo,
            content_type=content_type
        )

        response['Content-Disposition'] = (
            f'attachment; filename="{nombre_archivo}"'
        )

        response['X-Respaldo-Token'] = token
        response['Cache-Control'] = 'no-store'

        return response


# class EliminarUsuarioConRespaldoAPIView(APIView):
#     permission_classes = [IsAuthenticated, IsAdminUser]

#     def delete(self, request, id_usuario):

#         # Proteger al administrador principal.
#         if id_usuario == ADMIN_PROTEGIDO_ID:
#             return Response(
#                 {
#                     'detail': 'No se puede eliminar al administrador principal.',
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         # Validar el token recibido desde Vue.
#         serializer = ConfirmarEliminacionSerializer(
#             data=request.data
#         )

#         if not serializer.is_valid():
#             return Response(
#                 serializer.errors,
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         token = serializer.validated_data['token_respaldo']

#         # Verificar la firma y vigencia del token.
#         try:
#             datos_token = signing.loads(
#                 token,
#                 salt=TOKEN_SALT,
#                 max_age=TOKEN_MAX_AGE
#             )

#         except signing.SignatureExpired:
#             return Response(
#                 {
#                     'detail': (
#                         'El respaldo ha expirado. '
#                         'Descarga uno nuevo antes de eliminar.'
#                     ),
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         except signing.BadSignature:
#             return Response(
#                 {
#                     'detail': 'El token del respaldo no es válido.',
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # Verificar que el token corresponda al usuario solicitado.
#         if datos_token.get('id_usuario') != id_usuario:
#             return Response(
#                 {
#                     'detail': 'El respaldo no corresponde al usuario seleccionado.',
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         hash_esperado = datos_token.get('hash')

#         # Eliminar las huellas del sensor y después los registros de la BD.
#         try:
#             resultado = eliminar_usuario_completo(
#                 id_usuario,
#                 hash_esperado,
#                 eliminar_en_sensor=eliminar_huella_en_dispositivo
#             )

#         except DjangoValidationError as error:
#             return Response(
#                 {
#                     'detail': error.messages[0],
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         if resultado is False:
#             return Response(
#                 {'detail': 'El usuario ya no existe.'},
#                 status=status.HTTP_404_NOT_FOUND
#             )

#         if resultado is None:
#             return Response(
#                 {
#                     'detail': (
#                         'Los datos cambiaron después de descargar el respaldo. '
#                         'Descarga uno nuevo.'
#                     ),
#                     'eliminacion_completa': False
#                 },
#                 status=status.HTTP_409_CONFLICT
#             )

#         return Response(
#             {
#                 'detail': 'Usuario y huellas eliminados correctamente.',
#                 'id_usuario': id_usuario,
#                 'eliminacion_completa': True
#             },
#             status=status.HTTP_200_OK
#         )

class EliminarUsuarioConRespaldoAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def delete(self, request, id_usuario):
        if id_usuario == ADMIN_PROTEGIDO_ID:
            return Response(
                {
                    'detail': 'No se puede eliminar al administrador principal.',
                    'eliminacion_completa': False,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        usuario = Usuarios.objects.filter(id_usuario=id_usuario).first()
        if not usuario:
            return Response(
                {'detail': 'El usuario ya no existe.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Verificar si el usuario tiene al menos una asistencia registrada
        tiene_asistencias = Asistencias.objects.filter(
            huellas_id_huella__usuarios_id_usuario_id=id_usuario
        ).exists()

        hash_esperado = None

        if tiene_asistencias:
            serializer = ConfirmarEliminacionSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(
                    serializer.errors, status=status.HTTP_400_BAD_REQUEST
                )

            token = serializer.validated_data.get('token_respaldo')
            if not token:
                return Response(
                    {
                        'detail': (
                            'Este usuario tiene asistencias registradas. '
                            'Debes descargar un respaldo antes de eliminarlo.'
                        ),
                        'eliminacion_completa': False,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                datos_token = signing.loads(
                    token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE
                )
            except signing.SignatureExpired:
                return Response(
                    {
                        'detail': (
                            'El respaldo ha expirado. Descarga uno nuevo'
                            ' antes de eliminar.'
                        ),
                        'eliminacion_completa': False,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except signing.BadSignature:
                return Response(
                    {
                        'detail': 'El token del respaldo no es válido.',
                        'eliminacion_completa': False,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if datos_token.get('id_usuario') != id_usuario:
                return Response(
                    {
                        'detail': (
                            'El respaldo no corresponde al usuario'
                            ' seleccionado.'
                        ),
                        'eliminacion_completa': False,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            hash_esperado = datos_token.get('hash')

        # Eliminar huellas del sensor y luego todos los registros de la BD
        try:
            resultado = eliminar_usuario_completo(
                id_usuario,
                hash_esperado,
                eliminar_en_sensor=eliminar_huella_en_dispositivo,
            )
        except DjangoValidationError as error:
            return Response(
                {'detail': error.messages[0], 'eliminacion_completa': False},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if resultado is False:
            return Response(
                {'detail': 'El usuario ya no existe.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if resultado is None:
            return Response(
                {
                    'detail': (
                        'Los datos cambiaron después de descargar el'
                        ' respaldo. Descarga uno nuevo.'
                    ),
                    'eliminacion_completa': False,
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                'detail': 'Usuario y registros eliminados correctamente.',
                'id_usuario': id_usuario,
                'eliminacion_completa': True,
            },
            status=status.HTTP_200_OK,
        )