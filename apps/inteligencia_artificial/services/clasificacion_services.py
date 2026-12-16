
# apps/inteligencia_artificial/services/clasificacion_services.py

import joblib
import pandas as pd

from pathlib import Path

RUTA_MODELO = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "modelo_asistencia_nexos.joblib"
)

_paquete = joblib.load(RUTA_MODELO)

def obtener_minimo_jornadas_evaluadas():
    return _paquete["minimo_jornadas_evaluadas"]

def clasificar_trabajador(datos):

    minimo = _paquete["minimo_jornadas_evaluadas"]

    if datos["jornadas_evaluadas"] < minimo:
        return {
            "clasificacion": "DATOS_INSUFICIENTES",
            "mensaje": "Se necesitan más jornadas evaluadas.",
            "clasificado": False
        }

    caracteristicas = _paquete["caracteristicas"]

    entrada = pd.DataFrame([{
        "porcentaje_asistencia": datos["porcentaje_asistencia"],
        "porcentaje_tardanzas": datos["porcentaje_tardanzas"],
        "porcentaje_faltas": datos["porcentaje_faltas"],
        "promedio_minutos_tardanza": (
            datos["minutos_tardanza_total"]
            / datos["tardanzas"]
            if datos["tardanzas"] > 0 else 0
        )
    }])[caracteristicas]

    escalado = _paquete["scaler"].transform(entrada)

    cluster = int(
        _paquete["modelo"].predict(escalado)[0]
    )

    return {
        "cluster": cluster,
        "clasificacion": _paquete["clasificaciones"][cluster],
        "clasificado": True
    }
