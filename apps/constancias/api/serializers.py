from rest_framework import serializers
from apps.usuarios.models import Usuarios


class PracticanteSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(
        source='get_full_name',
        read_only=True
    )

    class Meta:
        model = Usuarios
        fields = ['id_usuario', 'nombre_completo', 'dni']


class ConstanciaSerializer(serializers.Serializer):
    id_usuario = serializers.IntegerField()

    instituto = serializers.ChoiceField(
        choices=['SENATI', 'TECNOTRONIC']
    )

    empresa = serializers.ChoiceField(
        choices=['NEXOS_TIENDAS', 'GRUPO_NEXOS']
    )

    carrera = serializers.CharField(max_length=150)
    modulo = serializers.CharField(max_length=150, required=False, allow_blank=True)
    area = serializers.CharField(max_length=100)
    cargo = serializers.CharField(max_length=100)
    lugar_emision = serializers.CharField(max_length=100)

    def validate_carrera(self, value):
        if not value.strip():
            raise serializers.ValidationError('Ingrese la carrera profesional.')
        return value.strip()

    def validate_area(self, value):
        if not value.strip():
            raise serializers.ValidationError('Ingrese el área o departamento.')
        return value.strip()

    def validate_cargo(self, value):
        if not value.strip():
            raise serializers.ValidationError('Ingrese el cargo desempeñado.')
        return value.strip()
    
class TrabajadorSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(
        source='get_full_name',
        read_only=True
    )

    class Meta:
        model = Usuarios
        fields = ['id_usuario', 'nombre_completo', 'dni']


class CertificadoTrabajoSerializer(serializers.Serializer):
    id_usuario = serializers.IntegerField()

    tratamiento = serializers.ChoiceField(
        choices=['SR.', 'SRA.', 'SRTA.'],
        default='SR.'
    )

    empresa = serializers.ChoiceField(
        choices=['NEXOS_TIENDAS', 'GRUPO_NEXOS']
    )

    area = serializers.CharField(max_length=100)
    cargo = serializers.CharField(max_length=100)
    fecha_inicio = serializers.DateField()
    fecha_fin = serializers.DateField()
    lugar_emision = serializers.CharField(max_length=100, default='Juliaca')

    def validate_area(self, value):
        if not value.strip():
            raise serializers.ValidationError('Ingrese el área.')
        return value.strip()

    def validate_cargo(self, value):
        if not value.strip():
            raise serializers.ValidationError('Ingrese el cargo desempeñado.')
        return value.strip()

    def validate(self, attrs):
        if attrs['fecha_fin'] < attrs['fecha_inicio']:
            raise serializers.ValidationError({
                'fecha_fin': 'La fecha de término no puede ser anterior a la fecha de inicio.'
            })
        return attrs