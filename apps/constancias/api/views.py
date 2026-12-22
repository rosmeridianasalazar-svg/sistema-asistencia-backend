from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser

from apps.usuarios.models import Usuarios
from apps.constancias.api.serializers import (
    PracticanteSerializer,
    ConstanciaSerializer,
    TrabajadorSerializer,
    CertificadoTrabajoSerializer,
)
from apps.constancias.services.datos_constancia_service import (
    listar_practicantes,
    obtener_datos_practicante,
)
from apps.constancias.services.pdf_constancia_service import (
    generar_pdf_constancia,
)
from apps.constancias.services.pdf_certificado_service import (
    generar_pdf_certificado,
)

FILTRO_ROLES_TRABAJADORES = (
    Q(id_rol__nombre__iexact='EMPLEADO') |
    Q(id_rol__nombre__iexact='ADMINISTRADOR'))

class PracticantesAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        practicantes = listar_practicantes()
        serializer = PracticanteSerializer(practicantes, many=True)
        return Response(serializer.data)


class DatosPracticanteAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request, id_usuario):
        datos = obtener_datos_practicante(id_usuario)
        return Response(datos)


class GenerarConstanciaAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):
        serializer = ConstanciaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        formulario = serializer.validated_data
        datos = obtener_datos_practicante(formulario['id_usuario'])

        pdf = generar_pdf_constancia(datos, formulario)

        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = (
            'attachment; filename="constancia_practicas.pdf"'
        )
        return response

class TrabajadoresAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        trabajadores = Usuarios.objects.filter(
            FILTRO_ROLES_TRABAJADORES
        ).order_by('nombre', 'apellido_paterno')

        serializer = TrabajadorSerializer(trabajadores, many=True)
        return Response(serializer.data)

class GenerarCertificadoTrabajoAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):
        serializer = CertificadoTrabajoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        formulario = serializer.validated_data

        trabajador = get_object_or_404(
            Usuarios,
            FILTRO_ROLES_TRABAJADORES,
            id_usuario=formulario['id_usuario'],
        )

        usuario_data = TrabajadorSerializer(trabajador).data
        pdf = generar_pdf_certificado(usuario_data, formulario)

        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = (
            f'attachment; filename="certificado_trabajo_{trabajador.dni}.pdf"'
        )
        return response