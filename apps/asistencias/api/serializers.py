from datetime import timedelta
from rest_framework import serializers
from apps.asistencias.models import Asistencias
from django.utils import timezone

ESTADOS_ASISTENCIA = [
    'REGISTRADA',
    'PUNTUAL',
    'TARDANZA',
    'JUSTIFICADO',
    'FALTA',
]


class MarcacionSerializer(serializers.Serializer):
    huella_id_sensor = serializers.IntegerField(min_value=1, max_value=127)
    fecha_hora = serializers.DateTimeField()
    dispositivo_id = serializers.CharField(max_length=50)


class AsistenciaFiltroSerializer(serializers.Serializer):
    fecha = serializers.DateField(required=False)
    fecha_inicio = serializers.DateField(required=False)
    fecha_fin = serializers.DateField(required=False)
    usuario_id = serializers.IntegerField(required=False, min_value=1)

    tipo_evento = serializers.ChoiceField(
        choices=['ENTRADA', 'SALIDA'],
        required=False,
    )

    estado = serializers.ChoiceField(
        choices=ESTADOS_ASISTENCIA,
        required=False,
    )

    busqueda = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
    )

    def validate(self, attrs):
        inicio = attrs.get('fecha_inicio')
        fin = attrs.get('fecha_fin')
        fecha = attrs.get('fecha')

        if inicio and fin and inicio > fin:
            raise serializers.ValidationError({
                'fecha_fin': 'La fecha final no puede ser anterior a la inicial.'
            })

        if fecha and (inicio or fin):
            raise serializers.ValidationError(
                'Utiliza una fecha específica o un rango, no ambos.'
            )

        return attrs


class AsistenciaSerializer(serializers.ModelSerializer):
    trabajador = serializers.SerializerMethodField()
    huella = serializers.SerializerMethodField()

    class Meta:
        model = Asistencias
        fields = [
            'id_asistencia',
            'fecha_hora_evento',
            'fecha_hora_recepcion',
            'tipo_evento',
            'confianza',
            'estado_asistencia',
            'trabajador',
            'huella',
        ]

    def get_trabajador(self, obj):
        usuario = obj.huellas_id_huella.usuarios_id_usuario

        return {
            'id_usuario': usuario.id_usuario,
            'dni': usuario.dni,
            'nombre': ' '.join(filter(None, [
                usuario.nombre,
                usuario.apellido_paterno,
                usuario.apellido_materno,
            ])),
            'rol': usuario.id_rol.nombre if usuario.id_rol else None,
        }

    def get_huella(self, obj):
        huella = obj.huellas_id_huella

        return {
            'id_huella': huella.id_huella,
            'huella_id_sensor': huella.huella_id_sensor,
            'mano': huella.mano,
            'dedo': huella.dedo,
        }


# class JornadaBaseSerializer(serializers.Serializer):
#     fecha_hora_entrada = serializers.DateTimeField()
#     estado_entrada = serializers.ChoiceField(
#         choices=['REGISTRADA', 'PUNTUAL', 'TARDANZA', 'JUSTIFICADO']
#     )
#     fecha_hora_salida = serializers.DateTimeField()
#     estado_salida = serializers.ChoiceField(
#         choices=['REGISTRADA', 'JUSTIFICADO']
#     )

#     def validate(self, attrs):
#         entrada = attrs['fecha_hora_entrada']
#         salida = attrs['fecha_hora_salida']

#         if not timezone.is_aware(entrada) or not timezone.is_aware(salida):
#             raise serializers.ValidationError(
#                 'Las fechas deben incluir zona horaria.'
#             )

#         entrada_local = timezone.localtime(entrada)
#         salida_local = timezone.localtime(salida)

#         if entrada_local.date() != salida_local.date():
#             raise serializers.ValidationError(
#                 'La entrada y la salida deben pertenecer al mismo día.'
#             )

#         if salida <= entrada:
#             raise serializers.ValidationError({
#                 'fecha_hora_salida': 'La salida debe ser posterior a la entrada.'
#             })

#         if salida - entrada < timedelta(hours=1):
#             raise serializers.ValidationError({
#                 'fecha_hora_salida': (
#                     'La jornada debe tener una duración mínima de una hora.'
#                 )
#             })


#         return attrs


class JornadaBaseSerializer(serializers.Serializer):
    fecha_hora_entrada = serializers.DateTimeField()
    estado_entrada = serializers.ChoiceField(
        choices=['REGISTRADA', 'PUNTUAL', 'TARDANZA', 'JUSTIFICADO', 'FALTA']
    )
    fecha_hora_salida = serializers.DateTimeField(required=False, allow_null=True)
    estado_salida = serializers.ChoiceField(
        choices=['REGISTRADA', 'JUSTIFICADO'],
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        entrada = attrs['fecha_hora_entrada']
        estado_entrada = attrs['estado_entrada']
        salida = attrs.get('fecha_hora_salida')

        if not timezone.is_aware(entrada):
            raise serializers.ValidationError(
                'La fecha de entrada debe incluir zona horaria.'
            )

        # Si es FALTA, no exigimos salida
        if estado_entrada == 'FALTA':
            attrs['fecha_hora_salida'] = None
            attrs['estado_salida'] = None
            return attrs

        # Para el resto de estados, la salida sigue siendo obligatoria
        if not salida or not attrs.get('estado_salida'):
            raise serializers.ValidationError(
                'La fecha y estado de salida son obligatorios para jornadas asistidas o justificadas.'
            )

        if not timezone.is_aware(salida):
            raise serializers.ValidationError(
                'La fecha de salida debe incluir zona horaria.'
            )

        entrada_local = timezone.localtime(entrada)
        salida_local = timezone.localtime(salida)

        if entrada_local.date() != salida_local.date():
            raise serializers.ValidationError(
                'La entrada y la salida deben pertenecer al mismo día.'
            )

        if salida <= entrada:
            raise serializers.ValidationError({
                'fecha_hora_salida': 'La salida debe ser posterior a la entrada.'
            })

        if salida - entrada < timedelta(hours=1):
            raise serializers.ValidationError({
                'fecha_hora_salida': (
                    'La jornada debe tener una duración mínima de una hora.'
                )
            })

        return attrs

class JornadaCrearSerializer(JornadaBaseSerializer):
    usuario_id = serializers.IntegerField(min_value=1)


class JornadaActualizarSerializer(JornadaBaseSerializer):
    pass