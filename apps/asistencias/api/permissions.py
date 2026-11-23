import secrets

from django.conf import settings
from rest_framework.permissions import BasePermission


class EsDispositivoAutorizado(BasePermission):

    def has_permission(self, request, view):
        token_configurado = getattr(settings, 'DISPOSITIVO_API_TOKEN', '')
        token_recibido = request.headers.get('X-DEVICE-TOKEN', '')

        return bool(
            token_configurado
            and token_recibido
            and secrets.compare_digest(token_configurado, token_recibido)
        )