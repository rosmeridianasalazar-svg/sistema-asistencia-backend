from rest_framework import serializers


# class ConfirmarEliminacionSerializer(serializers.Serializer):
#     token_respaldo = serializers.CharField(
#         required=True,
#         allow_blank=False
#     )

class ConfirmarEliminacionSerializer(serializers.Serializer):
    token_respaldo = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=''
    )
