
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from apps.usuarios.models import Usuarios

from apps.inteligencia_artificial.services.extraccion_datos import (
    generar_dataframe_asistencias,
    obtener_periodo,
)

from apps.inteligencia_artificial.services.clasificacion_services import (
    clasificar_trabajador,
    obtener_minimo_jornadas_evaluadas,
)

# Ajusta esta importación si tus permisos están en otro archivo.
from apps.autenticacion.permissions import (
    EsAdministrador,
    EsAdministradorOPropietario,
)


def obtener_datos_trabajador(id_usuario, dataframe=None):

    if dataframe is None:
        dataframe = generar_dataframe_asistencias()

    usuario = get_object_or_404(
        Usuarios,
        id_usuario=id_usuario,
    )

    registro = dataframe[
        dataframe["id_usuario"] == id_usuario
    ]

    minimo = obtener_minimo_jornadas_evaluadas()

    # Si el trabajador no tiene jornadas programadas
    # dentro del periodo, se devuelve un registro sin datos.
    if registro.empty:

        datos = {
            "id_usuario": usuario.id_usuario,
            "nombre": usuario.get_full_name(),
            "dias_programados": 0,
            "dias_asistidos": 0,
            "dias_puntuales": 0,
            "tardanzas": 0,
            "faltas_injustificadas": 0,
            "faltas_justificadas": 0,
            "jornadas_pendientes": 0,
            "minutos_tardanza_total": 0,
            "jornadas_evaluadas": 0,
            "porcentaje_asistencia": 0,
            "porcentaje_tardanzas": 0,
            "porcentaje_faltas": 0,
        }

    else:
        datos = registro.iloc[0].to_dict()
    datos["telefono"] = (
        getattr(usuario, "telefono", None)
        or getattr(usuario, "celular", None)
    )

    resultado_clasificacion = clasificar_trabajador(datos)

    fecha_inicio, fecha_fin = obtener_periodo()

    return {
        "id_usuario": usuario.id_usuario,
        "nombre": usuario.get_full_name(),
        "rol": usuario.id_rol.nombre,
        "periodo": {
            "fecha_inicio": fecha_inicio.isoformat(),
            "fecha_fin": fecha_fin.isoformat(),
            "dias": 30,
        },
        "minimo_jornadas_evaluadas": minimo,
        "estadisticas": {
            "dias_programados": int(datos["dias_programados"]),
            "dias_asistidos": int(datos["dias_asistidos"]),
            "dias_puntuales": int(datos["dias_puntuales"]),
            "tardanzas": int(datos["tardanzas"]),
            "faltas_injustificadas": int(
                datos["faltas_injustificadas"]
            ),
            "faltas_justificadas": int(
                datos["faltas_justificadas"]
            ),
            "jornadas_pendientes": int(
                datos["jornadas_pendientes"]
            ),
            "minutos_tardanza_total": int(
                datos["minutos_tardanza_total"]
            ),
            "jornadas_evaluadas": int(
                datos["jornadas_evaluadas"]
            ),
            "porcentaje_asistencia": float(
                datos["porcentaje_asistencia"]
            ),
            "porcentaje_tardanzas": float(
                datos["porcentaje_tardanzas"]
            ),
            "porcentaje_faltas": float(
                datos["porcentaje_faltas"]
            ),
        },
        "clasificacion": resultado_clasificacion.get(
            "clasificacion"
        ),
        "mensaje": resultado_clasificacion.get(
            "mensaje",
            "Análisis de asistencia generado correctamente.",
        ),
        "clasificado": resultado_clasificacion.get(
            "clasificado",
            False,
        ),
        "cluster": resultado_clasificacion.get("cluster"),
         "es_critico": resultado_clasificacion.get("es_critico", False),
        "url_whatsapp": resultado_clasificacion.get("url_whatsapp"),
    }


class MiAnalisisAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
        EsAdministradorOPropietario,
    ]

    def get(self, request):

        self.check_object_permissions(request, request.user)

        dataframe = generar_dataframe_asistencias()

        resultado = obtener_datos_trabajador(
            request.user.id_usuario,
            dataframe,
        )

        return Response(resultado, status=status.HTTP_200_OK)


class TrabajadoresAnalisisAPIView(APIView):

    permission_classes = [EsAdministrador]

    def get(self, request):

        dataframe = generar_dataframe_asistencias()

        usuarios = Usuarios.objects.filter(
            estado=True,
        ).select_related("id_rol").order_by(
            "apellido_paterno",
            "apellido_materno",
            "nombre",
        )

        resultados = []

        for usuario in usuarios:

            resultado = obtener_datos_trabajador(
                usuario.id_usuario,
                dataframe,
            )

            resultados.append(resultado)

        return Response(
            {
                "total_trabajadores": len(resultados),
                "resultados": resultados,
            },
            status=status.HTTP_200_OK,
        )


class TrabajadorAnalisisDetailAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
        EsAdministradorOPropietario,
    ]

    def get(self, request, id_usuario):

        usuario = get_object_or_404(
            Usuarios.objects.select_related("id_rol"),
            id_usuario=id_usuario,
            estado=True,
        )

        self.check_object_permissions(request, usuario)

        dataframe = generar_dataframe_asistencias()

        resultado = obtener_datos_trabajador(
            usuario.id_usuario,
            dataframe,
        )

        return Response(
            resultado,
            status=status.HTTP_200_OK,
        )
