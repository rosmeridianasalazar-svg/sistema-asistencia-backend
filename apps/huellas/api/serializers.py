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


class HuellaDetalleSerializer(serializers.ModelSerializer):

    nombre_usuario = serializers.CharField(
        source='usuarios_id_usuario.nombre',
        read_only=True
    )

    apellido_paterno = serializers.CharField(
        source='usuarios_id_usuario.apellido_paterno',
        read_only=True
    )

    class Meta:
        model = Huellas
        fields = [
            'id_huella',
            'usuarios_id_usuario',
            'nombre_usuario',
            'apellido_paterno',
            'huella_id_sensor',
            'mano',
            'dedo',
            'estado_huella',
            'fecha_registro',
        ]
        read_only_fields = fields