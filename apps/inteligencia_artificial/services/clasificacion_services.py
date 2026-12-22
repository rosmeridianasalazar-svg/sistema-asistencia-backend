
# # apps/inteligencia_artificial/services/clasificacion_services.py

# import joblib
# import pandas as pd

# from pathlib import Path

# RUTA_MODELO = (
#     Path(__file__).resolve().parent.parent
#     / "models"
#     / "modelo_asistencia_nexos.joblib"
# )

# _paquete = joblib.load(RUTA_MODELO)

# def obtener_minimo_jornadas_evaluadas():
#     return _paquete["minimo_jornadas_evaluadas"]

# def clasificar_trabajador(datos):

#     minimo = _paquete["minimo_jornadas_evaluadas"]

#     if datos["jornadas_evaluadas"] < minimo:
#         return {
#             "clasificacion": "DATOS_INSUFICIENTES",
#             "mensaje": "Se necesitan más jornadas evaluadas.",
#             "clasificado": False
#         }

#     caracteristicas = _paquete["caracteristicas"]

#     entrada = pd.DataFrame([{
#         "porcentaje_asistencia": datos["porcentaje_asistencia"],
#         "porcentaje_tardanzas": datos["porcentaje_tardanzas"],
#         "porcentaje_faltas": datos["porcentaje_faltas"],
#         "promedio_minutos_tardanza": (
#             datos["minutos_tardanza_total"]
#             / datos["tardanzas"]
#             if datos["tardanzas"] > 0 else 0
#         )
#     }])[caracteristicas]

#     escalado = _paquete["scaler"].transform(entrada)

#     cluster = int(
#         _paquete["modelo"].predict(escalado)[0]
#     )

#     return {
#         "cluster": cluster,
#         "clasificacion": _paquete["clasificaciones"][cluster],
#         "clasificado": True
#     }


# apps/inteligencia_artificial/services/clasificacion_services.py
import re
import urllib.parse
import joblib
import pandas as pd
from pathlib import Path

RUTA_MODELO = (
    Path(__file__).resolve().parent.parent / "models" / "modelo_asistencia_nexos.joblib"
)

_paquete = joblib.load(RUTA_MODELO)

def obtener_minimo_jornadas_evaluadas():
    return _paquete["minimo_jornadas_evaluadas"]

def _formatear_telefono_peru(telefono_raw):
    if not telefono_raw:
        return None
    solo_digitos = re.sub(r"\D", "", str(telefono_raw))
    if len(solo_digitos) == 9 and solo_digitos.startswith("9"):
        return f"51{solo_digitos}"
    if len(solo_digitos) == 11 and solo_digitos.startswith("51"):
        return solo_digitos
    return solo_digitos if len(solo_digitos) >= 9 else None

def generar_link_whatsapp(datos, clasificacion, promedio_tardanza):
    telefono_raw = (
        datos.get("telefono")
        or datos.get("celular")
        or datos.get("whatsapp")
    )
    telefono_destino = _formatear_telefono_peru(telefono_raw)

    if not telefono_destino:
        return None

    nombre = datos.get("nombre", "Colaborador")
    asistencia = round(datos.get("porcentaje_asistencia", 0), 2)
    tardanzas = round(datos.get("porcentaje_tardanzas", 0), 2)
    faltas = round(datos.get("porcentaje_faltas", 0), 2)
    faltas_inj = datos.get("faltas_injustificadas", 0)
    jornadas = datos.get("jornadas_evaluadas", 0)

    mensaje = (
        f"*AVISO DE ASISTENCIA - NEXOS TIENDAS S.A.C.*\n\n"
        f"Hola *{nombre}*,\n"
        f"Nuestro sistema de control ha detectado un estado crítico en tu registro de asistencia reciente:\n\n"
        f"• *Estado:* {clasificacion}\n"
        f"• *Jornadas evaluadas:* {jornadas}\n"
        f"• *Asistencia:* {asistencia}%\n"
        f"• *Faltas:* {faltas}% ({faltas_inj} injustificadas)\n"
        f"• *Tardanzas:* {tardanzas}% (Prom. {round(promedio_tardanza, 1)} min)\n\n"
        f"Por favor, comunícate con el área de Recursos Humanos o tu supervisor directo para regularizar tu situación."
    )
    mensaje_codificado = urllib.parse.quote(mensaje)
    dominio = "whatsapp.com"
    subdominio = "api"
    ruta = "send"
    return f"https://{subdominio}.{dominio}/{ruta}?phone={telefono_destino}&text={mensaje_codificado}"
def clasificar_trabajador(datos):
    minimo = _paquete["minimo_jornadas_evaluadas"]

    if datos["jornadas_evaluadas"] < minimo:
        return {
            "clasificacion": "DATOS_INSUFICIENTES",
            "mensaje": "Se necesitan más jornadas evaluadas.",
            "clasificado": False,
            "es_critico": False,
            "url_whatsapp": None
        }

    caracteristicas = _paquete["caracteristicas"]
    promedio_tardanza = (
        datos["minutos_tardanza_total"] / datos["tardanzas"]
        if datos["tardanzas"] > 0 else 0
    )

    entrada = pd.DataFrame([{
        "porcentaje_asistencia": datos["porcentaje_asistencia"],
        "porcentaje_tardanzas": datos["porcentaje_tardanzas"],
        "porcentaje_faltas": datos["porcentaje_faltas"],
        "promedio_minutos_tardanza": promedio_tardanza
    }])[caracteristicas]

    escalado = _paquete["scaler"].transform(entrada)
    cluster = int(_paquete["modelo"].predict(escalado)[0])
    clasificacion = _paquete["clasificaciones"][cluster]

    es_critico = (clasificacion == "Ausencias frecuentes")
    url_whatsapp = generar_link_whatsapp(datos, clasificacion, promedio_tardanza) if es_critico else None

    return {
        "cluster": cluster,
        "clasificacion": clasificacion,
        "clasificado": True,
        "es_critico": es_critico,
        "url_whatsapp": url_whatsapp
    }
