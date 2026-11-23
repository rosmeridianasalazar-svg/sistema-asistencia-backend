from rest_framework import serializers

from apps.huellas.models import Huellas
from apps.usuarios.models import Usuarios


class HuellaRegistroSerializer(serializers.Serializer):

    usuarios_id_usuario = serializers.PrimaryKeyRelatedField(
        queryset=Usuarios.objects.filter(estado=True)
    )

    mano = serializers.ChoiceField(
        choices=Huellas.MANOS
    )

    dedo = serializers.ChoiceField(
        choices=Huellas.DEDOS
    )
    
    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Debe enviar al menos un campo para actualizar (usuarios_id_usuario, mano o dedo)."
            )
        return attrs


class HuellaActualizarSerializer(serializers.Serializer):

    usuarios_id_usuario = serializers.PrimaryKeyRelatedField(
        queryset=Usuarios.objects.filter(estado=True),
        required=False
    )

    mano = serializers.ChoiceField(
        choices=Huellas.MANOS,
        required=False
    )

    dedo = serializers.ChoiceField(
        choices=Huellas.DEDOS,
        required=False
    )


class HuellaDetalleSerializer(serializers.ModelSerializer):

    nombre_usuario = serializers.CharField(
        source='usuarios_id_usuario.nombre',
        read_only=True
    )

    apellido_paterno = serializers.CharField(
        source='usuarios_id_usuario.apellido_paterno',
        read_only=True
    )

    apellido_materno = serializers.CharField(
        source='usuarios_id_usuario.apellido_materno',
        read_only=True
    )

    dni = serializers.CharField(
        source='usuarios_id_usuario.dni',
        read_only=True
    )

    rol = serializers.CharField(
        source='usuarios_id_usuario.id_rol.nombre',
        read_only=True
    )

    class Meta:
        model = Huellas

        fields = [
            'id_huella',
            'usuarios_id_usuario',
            'nombre_usuario',
            'apellido_paterno',
            'apellido_materno',
            'dni',
            'rol',
            'huella_id_sensor',
            'mano',
            'dedo',
            'estado_huella',
            'fecha_registro',
        ]

        read_only_fields = fields