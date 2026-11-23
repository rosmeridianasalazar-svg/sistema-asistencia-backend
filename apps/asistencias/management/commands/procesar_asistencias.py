from collections import defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.asistencias.models import Asistencias
from apps.horarios.selectors.horario_selectors import obtener_asignaciones_vigentes
from apps.asistencias.selectors.asistencia_selectors import (
    obtener_asistencias_jornada,
    obtener_huella_activa,
)
from apps.asistencias.services.asistencia_services import (
    _bloquear_jornada,
    _fecha_hora_local,
)


class Command(BaseCommand):
    help = 'Procesa faltas y salidas automáticas.'

    def handle(self, *args, **options):
        ahora = timezone.localtime()
        fecha = ahora.date()

        asignaciones = obtener_asignaciones_vigentes(fecha=fecha)
        trabajadores = defaultdict(list)

        for asignacion in asignaciones:
            usuario = asignacion.usuarios_id_usuario
            trabajadores[usuario.id_usuario].append(asignacion)

        for usuario_id, asignaciones_usuario in trabajadores.items():
            usuario = asignaciones_usuario[0].usuarios_id_usuario

            if len(asignaciones_usuario) != 1:
                self.stdout.write(
                    self.style.WARNING(
                        f'Usuario {usuario_id}: tiene varias asignaciones vigentes.'
                    )
                )
                continue

            try:
                with transaction.atomic():
                    _bloquear_jornada(usuario.id_usuario, fecha)

                    horario = asignaciones_usuario[0].horario_id_horario

                    entrada_programada = _fecha_hora_local(
                        fecha, horario.hora_entrada
                    )
                    salida_programada = _fecha_hora_local(
                        fecha, horario.hora_salida
                    )

                    limite_entrada = entrada_programada + timedelta(hours=2)

                    asistencias = list(
                        obtener_asistencias_jornada(usuario, fecha)
                    )

                    entrada = next(
                        (a for a in asistencias if a.tipo_evento == 'ENTRADA'),
                        None
                    )

                    salida = next(
                        (a for a in asistencias if a.tipo_evento == 'SALIDA'),
                        None
                    )

                    # Generar falta cuando vence el plazo de entrada.
                    if entrada is None and ahora >= limite_entrada:
                        huella = obtener_huella_activa(usuario)

                        if huella is None:
                            self.stdout.write(
                                self.style.WARNING(
                                    f'Usuario {usuario_id}: no tiene huella activa.'
                                )
                            )
                            continue

                        Asistencias.objects.create(
                            fecha_hora_evento=limite_entrada,
                            tipo_evento='ENTRADA',
                            confianza=1,
                            estado_asistencia='FALTA',
                            huellas_id_huella=huella
                        )

                        self.stdout.write(
                            f'Falta generada para usuario {usuario_id}.'
                        )

                    # Generar salida automática si existe entrada.
                    elif (
                        entrada is not None
                        and entrada.estado_asistencia != 'FALTA'
                        and salida is None
                    ):
                        salida_minima = (
                            entrada.fecha_hora_evento + timedelta(hours=2)
                        )

                        momento_salida = max(
                            salida_programada,
                            salida_minima
                        )

                        if ahora >= momento_salida:
                            Asistencias.objects.create(
                                fecha_hora_evento=momento_salida,
                                tipo_evento='SALIDA',
                                confianza=1,
                                estado_asistencia='REGISTRADA',
                                huellas_id_huella=entrada.huellas_id_huella
                            )

                            self.stdout.write(
                                f'Salida automática generada para usuario {usuario_id}.'
                            )

            except Exception as error:
                self.stdout.write(
                    self.style.ERROR(
                        f'Error procesando usuario {usuario_id}: {error}'
                    )
                )

        self.stdout.write(
            self.style.SUCCESS('Proceso de asistencias finalizado.')
        )