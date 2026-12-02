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