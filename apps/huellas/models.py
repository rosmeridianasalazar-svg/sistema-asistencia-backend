from django.db import models
from django.utils import timezone


class Huellas(models.Model):

    MANOS = [
        ('DERECHA', 'Derecha'),
        ('IZQUIERDA', 'Izquierda'),
    ]

    DEDOS = [
        ('PULGAR', 'Pulgar'),
        ('INDICE', 'Índice'),
        ('MEDIO', 'Medio'),
        ('ANULAR', 'Anular'),
        ('MENIQUE', 'Meñique'),
    ]

    id_huella = models.AutoField(primary_key=True)
    usuarios_id_usuario = models.ForeignKey(
        'usuarios.Usuarios',
        models.DO_NOTHING,
        db_column='usuarios_id_usuario',
        related_name='huellas'
    )
    huella_id_sensor = models.SmallIntegerField() #No agregamos unique=True a huella_id_sensor, porque esa regla ya está implementada
    mano = models.CharField(max_length=10, choices=MANOS)
    dedo = models.CharField(max_length=15, choices=DEDOS)
    estado_huella = models.BooleanField(default=True)
    fecha_registro = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = 'huellas'
        verbose_name = 'Huella'
        verbose_name_plural = 'Huellas'

    def __str__(self):
        return (
            f"{self.usuarios_id_usuario} - "
            f"{self.mano} - {self.dedo} "
            f"(Sensor: {self.huella_id_sensor})"
        )