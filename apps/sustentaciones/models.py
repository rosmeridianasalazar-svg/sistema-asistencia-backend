from django.db import models

# class Sustentaciones(models.Model):
#     id_sustentacion = models.AutoField(primary_key=True)
#     fecha_sustentacion = models.DateField()
#     titulo = models.CharField(max_length=150)
#     descripcion = models.CharField(max_length=500)
#     estado_sustentacion = models.CharField(max_length=20)
#     usuarios_id_usuario = models.ForeignKey('Usuarios', models.DB_CASCADE, db_column='usuarios_id_usuario')
#     asistencias_id_asistencia = models.ForeignKey('Asistencias', models.DB_SET_NULL, db_column='asistencias_id_asistencia', blank=True, null=True)

#     class Meta:
#         managed = False
#         db_table = 'sustentaciones'


class Sustentaciones(models.Model):
    id_sustentacion = models.AutoField(primary_key=True)
    fecha_sustentacion = models.DateField()
    titulo = models.CharField(max_length=150)
    descripcion = models.CharField(max_length=500)
    estado_sustentacion = models.CharField(max_length=20)
    
    # Si cambias a SET_NULL aquí, recuerda agregar null=True, blank=True
    usuarios_id_usuario = models.ForeignKey(
        'usuarios.Usuarios', 
        on_delete=models.DO_NOTHING, 
        db_column='usuarios_id_usuario'
    )
    
    # Para SET_NULL es obligatorio mantener null=True
    asistencias_id_asistencia = models.ForeignKey(
        'asistencias.Asistencias', 
        on_delete=models.SET_NULL, 
        db_column='asistencias_id_asistencia', 
        blank=True, 
        null=True
    )

    class Meta:
        managed = False
        db_table = 'sustentaciones'