from datetime import date
import os
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import status
from rest_framework.exceptions import PermissionDenied, NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import RetrieveAPIView

from apps.usuarios.models import Usuarios
from apps.autenticacion.permissions import EsAdministrador
from apps.asistencias.api.permissions import EsDispositivoAutorizado
from apps.asistencias.api.serializers import (
    MarcacionSerializer,
    AsistenciaFiltroSerializer,
    AsistenciaSerializer,
    JornadaCrearSerializer,
    JornadaActualizarSerializer,
)
from apps.asistencias.selectors.asistencia_selectors import (
    obtener_asistencias,
    obtener_jornadas,
    calcular_horas_trabajadas,
    obtener_resumenes_horas,
)
from apps.asistencias.services.asistencia_services import (
    registrar_marcacion,
    crear_jornada_manual,
    actualizar_jornada_manual,
    eliminar_jornada_manual,
    procesar_cierre_jornadas,
)


def obtener_rol(usuario):
    return getattr(getattr(usuario, 'id_rol', None), 'nombre', '')


def validar_rol_asistencias(usuario):
    if obtener_rol(usuario) not in [
        'Administrador', 'Empleado', 'Practicante'
    ]:
        raise PermissionDenied(
            'No tienes permiso para consultar asistencias.'
        )


def obtener_usuario_consulta(request, datos):
    usuario = request.user
    rol = obtener_rol(usuario)
    usuario_id = datos.get('usuario_id')

    validar_rol_asistencias(usuario)

    if rol != 'Administrador':
        if usuario_id and usuario_id != usuario.id_usuario:
            raise PermissionDenied(
                'No puedes consultar las asistencias de otro trabajador.'
            )
        return usuario

    if usuario_id:
        trabajador = Usuarios.objects.filter(
            id_usuario=usuario_id
        ).first()

        if trabajador is None:
            raise NotFound('El trabajador solicitado no existe.')

        return trabajador

    return None


def serializar_jornada(jornada):
    entrada = jornada['entrada']
    salida = jornada['salida']
    referencia = entrada or salida

    segundos = jornada['segundos']

    return {
        'fecha': jornada['fecha'],
        'trabajador': AsistenciaSerializer(referencia).data['trabajador'],
        'entrada': (
            AsistenciaSerializer(entrada).data if entrada else None
        ),
        'salida': (
            AsistenciaSerializer(salida).data if salida else None
        ),
        'total_segundos': segundos,
        'total_horas': round(segundos / 3600, 2),
        'duracion': (
            f'{segundos // 3600:02d}:'
            f'{(segundos % 3600) // 60:02d}'
            if segundos else None
        ),
    }


class MarcacionDispositivoAPIView(APIView):
    authentication_classes= []
    permission_classes = []

    def post(self, request):
        serializer = MarcacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        if datos['dispositivo_id'] != settings.MQTT_DEVICE_ID:
            return Response(
                {'mensaje': 'Dispositivo no reconocido.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            resultado = registrar_marcacion(
                huella_id_sensor=datos['huella_id_sensor'],
                confianza=80,
                fecha_hora_evento=datos['fecha_hora'],
            )

            codigo = (
                status.HTTP_201_CREATED
                if resultado['exito']
                else status.HTTP_400_BAD_REQUEST
            )

            return Response(resultado, status=codigo)

        except DjangoValidationError as error:
            return Response(
                {
                    'mensaje': 'No se pudo registrar la marcación.',
                    'errores': error.messages,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )


class AsistenciaPaginacion(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class AsistenciaListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        filtros = AsistenciaFiltroSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data

        trabajador = obtener_usuario_consulta(request, datos)

        parametros = {
            clave: valor
            for clave, valor in datos.items()
            if clave != 'usuario_id'
        }

        jornadas = obtener_jornadas(
            usuario=trabajador,
            **parametros,
        )

        paginador = AsistenciaPaginacion()
        pagina = paginador.paginate_queryset(
            jornadas, request, view=self
        )

        resultados = [
            serializar_jornada(jornada)
            for jornada in pagina
        ]

        return paginador.get_paginated_response(resultados)


class AsistenciaUsuariosAPIView(APIView):
    permission_classes = [EsAdministrador]

    def get(self, request):
        filtros = AsistenciaFiltroSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data

        if datos.get('usuario_id'):
            raise PermissionDenied(
                'Este endpoint muestra el listado general de trabajadores.'
            )

        return Response(
            obtener_resumenes_horas(
                fecha=datos.get('fecha'),
                fecha_inicio=datos.get('fecha_inicio'),
                fecha_fin=datos.get('fecha_fin'),
                busqueda=datos.get('busqueda'),
            )
        )


class AsistenciaResumenAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        filtros = AsistenciaFiltroSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data

        trabajador = obtener_usuario_consulta(request, datos)

        if trabajador is None:
            return Response(
                obtener_resumenes_horas(
                    fecha=datos.get('fecha'),
                    fecha_inicio=datos.get('fecha_inicio'),
                    fecha_fin=datos.get('fecha_fin'),
                    busqueda=datos.get('busqueda'),
                )
            )

        return Response(
            calcular_horas_trabajadas(
                trabajador,
                fecha=datos.get('fecha'),
                fecha_inicio=datos.get('fecha_inicio'),
                fecha_fin=datos.get('fecha_fin'),
            )
        )


class JornadaCrearAPIView(APIView):
    permission_classes = [EsAdministrador]

    def post(self, request):
        serializer = JornadaCrearSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        trabajador = Usuarios.objects.filter(
            id_usuario=datos['usuario_id']
        ).first()

        if trabajador is None:
            raise NotFound('El trabajador solicitado no existe.')

        try:
            entrada, salida = crear_jornada_manual(
                usuario=trabajador,
                fecha_hora_entrada=datos['fecha_hora_entrada'],
                estado_entrada=datos['estado_entrada'],
                fecha_hora_salida=datos['fecha_hora_salida'],
                estado_salida=datos['estado_salida'],
            )

            return Response(
                {
                    'mensaje': 'Jornada creada correctamente.',
                    'entrada': AsistenciaSerializer(entrada).data,
                    'salida': AsistenciaSerializer(salida).data,
                },
                status=status.HTTP_201_CREATED,
            )

        except DjangoValidationError as error:
            return Response(
                {'mensaje': error.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )


class JornadaDetalleAPIView(APIView):
    permission_classes = [EsAdministrador]

    def obtener_datos(self, usuario_id, fecha):
        trabajador = Usuarios.objects.filter(
            id_usuario=usuario_id
        ).first()

        if trabajador is None:
            raise NotFound('El trabajador solicitado no existe.')

        try:
            fecha_jornada = date.fromisoformat(fecha)
        except ValueError:
            raise NotFound('La fecha de la jornada no es válida.')

        return trabajador, fecha_jornada

    def patch(self, request, usuario_id, fecha):
        trabajador, fecha_jornada = self.obtener_datos(
            usuario_id, fecha
        )

        serializer = JornadaActualizarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        try:
            entrada, salida = actualizar_jornada_manual(
                usuario=trabajador,
                fecha=fecha_jornada,
                fecha_hora_entrada=datos['fecha_hora_entrada'],
                estado_entrada=datos['estado_entrada'],
                fecha_hora_salida=datos['fecha_hora_salida'],
                estado_salida=datos['estado_salida'],
            )

            return Response({
                'mensaje': 'Jornada actualizada correctamente.',
                'entrada': AsistenciaSerializer(entrada).data,
                'salida': AsistenciaSerializer(salida).data,
            })

        except DjangoValidationError as error:
            return Response(
                {'mensaje': error.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def delete(self, request, usuario_id, fecha):
        trabajador, fecha_jornada = self.obtener_datos(
            usuario_id, fecha
        )

        try:
            eliminados = eliminar_jornada_manual(
                trabajador,
                fecha_jornada,
            )

            return Response({
                'mensaje': 'Jornada eliminada correctamente.',
                'registros_eliminados': eliminados,
            })

        except DjangoValidationError as error:
            return Response(
                {'mensaje': error.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )


class AsistenciaDetailAPIView(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AsistenciaSerializer
    lookup_field = 'id_asistencia'
    lookup_url_kwarg = 'pk'

    def get_queryset(self):
        usuario = self.request.user
        rol = obtener_rol(usuario)
        validar_rol_asistencias(usuario)

        if rol == 'Administrador':
            return obtener_asistencias()

        return obtener_asistencias(usuario=usuario)
    
    
class ProcesarJornadasCronAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return self._ejecutar(request)

    def post(self, request):
        return self._ejecutar(request)

    def _ejecutar(self, request):
        token_recibido = request.headers.get(
            'X-Cron-Token'
        ) or request.query_params.get('token')
        token_esperado = os.environ.get(
            'CRON_API_TOKEN', getattr(settings, 'DISPOSITIVO_API_TOKEN', '')
        )

        if not token_esperado or token_recibido != token_esperado:
            return Response(
                {'detail': 'No autorizado.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        resultado = procesar_cierre_jornadas()
        return Response({'status': 'ok', **resultado}, status=status.HTTP_200_OK)
