from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser

from apps.constancias.api.serializers import (
    PracticanteSerializer,
    ConstanciaSerializer
)
from apps.constancias.services.datos_constancia_service import (
    listar_practicantes,
    obtener_datos_practicante
)
from apps.constancias.services.pdf_constancia_service import (
    generar_pdf_constancia
)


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