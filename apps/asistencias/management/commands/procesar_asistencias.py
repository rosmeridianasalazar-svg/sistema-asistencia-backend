from apps.asistencias.services.asistencia_services import (
    procesar_cierre_jornadas,
)
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Procesa faltas y salidas automáticas.'

    def handle(self, *args, **options):
        resultado = procesar_cierre_jornadas()
        self.stdout.write(
            self.style.SUCCESS(
                f"Proceso finalizado ({resultado['fecha']}): "
                f"{resultado['faltas_creadas']} faltas, "
                f"{resultado['salidas_creadas']} salidas automáticas."
            )
        )
