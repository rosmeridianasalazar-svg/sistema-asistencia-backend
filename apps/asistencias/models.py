from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class Asistencias(models.Model):

    TIPOS_EVENTO = [
        ('ENTRADA', 'Entrada'),
        ('SALIDA', 'Salida'),
    ]

    ESTADOS_ASISTENCIA = [
        ('REGISTRADA', 'Registrada'),
        ('PUNTUAL', 'Puntual'),
        ('TARDANZA', 'Tardanza'),
        ('JUSTIFICADO', 'Justificado'),
        ('FALTA', 'Falta'),
    ]

    id_asistencia = models.BigAutoField(primary_key=True)

    fecha_hora_evento = models.DateTimeField()

    fecha_hora_recepcion = models.DateTimeField(
        default=timezone.now
    )

    tipo_evento = models.CharField(
        max_length=10,
        choices=TIPOS_EVENTO
    )

    confianza = models.SmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100)
        ]
    )

    estado_asistencia = models.CharField(
        max_length=20,
        choices=ESTADOS_ASISTENCIA
    )

    huellas_id_huella = models.ForeignKey(
        'huellas.Huellas',
        models.DO_NOTHING,
        db_column='huellas_id_huella',
        related_name='asistencias'
    )

    class Meta:
        managed = False
        db_table = 'asistencias'
        verbose_name = 'Asistencia'
        verbose_name_plural = 'Asistencias'

    def __str__(self):
        return f'{self.tipo_evento} - {self.fecha_hora_evento}'