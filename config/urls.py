"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse

def ping(request):
    return HttpResponse("OK", status=200)

urlpatterns = [
    path('admin/', admin.site.urls),

    path('ping/', ping),
    
    path('api/', include('apps.roles.urls')),

    path('api/usuarios/',include('apps.usuarios.api.urls')),

    path('api/horarios/', include('apps.horarios.api.urls')),
    
    path('api/autenticacion/',include('apps.autenticacion.api.urls')),

    path('api/notificaciones/', include('apps.notificaciones.api.urls')),
    
    path('api/huellas/', include('apps.huellas.api.urls')),
     
    path('api/asistencias/',include('apps.asistencias.api.urls')),
     
    path('api/sustentaciones/', include('apps.sustentaciones.api.urls')),
     
    path('api/respaldos/', include('apps.respaldos.api.urls')),
     
    path('api/constancias/', include('apps.constancias.api.urls')),
    
    path('api/inteligencia/', include('apps.inteligencia_artificial.api.urls')),
]
