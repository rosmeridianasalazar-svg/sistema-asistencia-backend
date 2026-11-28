from rest_framework import serializers


class ConfirmarEliminacionSerializer(serializers.Serializer):
    token_respaldo = serializers.CharField(
        required=True,
        allow_blank=False
    )