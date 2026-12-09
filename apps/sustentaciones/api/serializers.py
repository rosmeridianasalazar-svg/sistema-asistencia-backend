from rest_framework import serializers
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.sustentaciones.models import Sustentaciones
from apps.asistencias.models import Asistencias
from apps.sustentaciones.services.sustentacion_service import (
    obtener_faltas,
    registrar_sustentacion,
)


def obtener_rol(usuario):
    return getattr(getattr(usuario, 'id_rol', None), 'nombre', '')


class FaltaSerializer(serializers.ModelSerializer):
    usuario_id = serializers.IntegerField(
        source='huellas_id_huella.usuarios_id_usuario.id_usuario',
        read_only=True
    )
    nombre_usuario = serializers.SerializerMethodField()

    class Meta:
        model = Asistencias
        fields = [
            'id_asistencia',
            'fecha_hora_evento',
            'estado_asistencia',
            'usuario_id',
            'nombre_usuario',
        ]

    def get_nombre_usuario(self, obj):
        usuario = obj.huellas_id_huella.usuarios_id_usuario

        return ' '.join(filter(None, [
            usuario.nombre,
            usuario.apellido_paterno,
            usuario.apellido_materno
        ]))


class RegistrarSustentacionSerializer(serializers.Serializer):
    asistencia_id = serializers.IntegerField()
    fecha_sustentacion = serializers.DateField()
    titulo = serializers.CharField(max_length=150)
    descripcion = serializers.CharField(max_length=500)

    def create(self, validated_data):
        request = self.context['request']
        usuario = request.user

        try:
            return registrar_sustentacion(
                asistencia_id=validated_data['asistencia_id'],
                fecha_sustentacion=validated_data['fecha_sustentacion'],
                titulo=validated_data['titulo'],
                descripcion=validated_data['descripcion'],
                usuario_solicitante=usuario,
                es_administrador=obtener_rol(usuario) == 'Administrador'
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)


class SustentacionSerializer(serializers.ModelSerializer):
    usuario_id = serializers.IntegerField(
        source='usuarios_id_usuario.id_usuario',
        read_only=True
    )
    nombre_usuario = serializers.SerializerMethodField()

    asistencia_id = serializers.IntegerField(
        source='asistencias_id_asistencia.id_asistencia',
        read_only=True
    )
    fecha_falta = serializers.DateTimeField(
        source='asistencias_id_asistencia.fecha_hora_evento',
        read_only=True
    )

    class Meta:
        model = Sustentaciones
        fields = [
            'id_sustentacion',
            'fecha_sustentacion',
            'titulo',
            'descripcion',
            'estado_sustentacion',
            'usuario_id',
            'nombre_usuario',
            'asistencia_id',
            'fecha_falta',
        ]

    def get_nombre_usuario(self, obj):
        usuario = obj.usuarios_id_usuario

        return ' '.join(filter(None, [
            usuario.nombre,
            usuario.apellido_paterno,
            usuario.apellido_materno
        ]))


class VerificarSustentacionSerializer(serializers.Serializer):
    estado_sustentacion = serializers.ChoiceField(
        choices=['APROBADA', 'RECHAZADA']
    )
    
class EditarSustentacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sustentaciones
        fields = [
            'fecha_sustentacion',
            'titulo',
            'descripcion',
        ]