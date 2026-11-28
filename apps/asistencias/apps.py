import os
import sys
from django.apps import AppConfig
from django.core.management import call_command


class AsistenciasConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.asistencias'

    def ready(self):
            # Evita que se ejecute al correr migraciones, tests o shell
            es_servidor = 'runserver' in sys.argv or 'gunicorn' in sys.argv[0] or 'uvicorn' in sys.argv[0]
            
            # Evita que runserver lo ejecute dos veces (por el proceso de recarga automática)
            es_proceso_principal = os.environ.get('RUN_MAIN') == 'true' or 'runserver' not in sys.argv

            if es_servidor and es_proceso_principal:
                try:
                    # Reemplaza 'nombre_de_tu_comando' por el nombre exacto de tu archivo en management/commands/
                    call_command('procesar_asistencias')
                except Exception as e:
                    print(f"Error ejecutando asistencias al inicio: {e}")