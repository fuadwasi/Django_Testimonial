"""
URL configuration for the TestimonialHub API.
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework import permissions

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path(
        'api/schema/',
        SpectacularAPIView.as_view(permission_classes=[permissions.AllowAny]),
        name='schema',
    ),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(
            url_name='schema',
            permission_classes=[permissions.AllowAny],
        ),
        name='swagger-ui',
    ),
    path('api/', include('accounts.urls')),
]
