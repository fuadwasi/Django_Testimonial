from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.validators import normalize_email

from .serializers import (
    CsrfSerializer,
    DetailSerializer,
    HealthSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .services import register_user_with_workspace


def _serialize_user(user):
    return {
        'id': str(user.pk),
        'email': user.email,
        'email_verified_at': user.email_verified_at,
        'timezone': user.timezone,
        'locale': user.locale,
    }


@extend_schema(responses=HealthSerializer)
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def health_view(request):
    """Simple health endpoint."""
    return Response({'status': 'ok'})


@extend_schema(responses=CsrfSerializer)
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def csrf_view(request):
    """Ensure a CSRF cookie is set for SPA clients using Django session auth."""
    return Response({'csrfToken': get_token(request)})


@extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def register_view(request):
    """Register an email-only user and atomically provision workspace + FREE subscription."""
    email = request.data.get('email') or ''
    password = request.data.get('password') or ''
    tz = request.data.get('timezone') or 'UTC'
    locale = request.data.get('locale') or 'en'
    workspace_name = request.data.get('workspace_name')

    try:
        user, _, _ = register_user_with_workspace(
            email=email,
            password=password,
            timezone=tz,
            locale=locale,
            workspace_name=workspace_name,
        )
    except DjangoValidationError as exc:
        messages = exc.messages if hasattr(exc, 'messages') else [str(exc)]
        return Response({'detail': list(messages)}, status=status.HTTP_400_BAD_REQUEST)

    login(request, user)
    return Response(_serialize_user(user), status=status.HTTP_201_CREATED)


@extend_schema(request=LoginSerializer, responses=UserSerializer)
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    """Authenticate by normalized email and password and start a Django session."""
    _, normalized_email = normalize_email(request.data.get('email') or '')
    password = request.data.get('password') or ''
    user = authenticate(request, username=normalized_email, password=password)
    if user is None:
        return Response(
            {'detail': 'Invalid email or password.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    login(request, user)
    return Response(_serialize_user(user), status=status.HTTP_200_OK)


@extend_schema(request=None, responses=DetailSerializer)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    """End the active Django session."""
    logout(request)
    return Response({'detail': 'Logged out.'}, status=status.HTTP_200_OK)


@extend_schema(responses=UserSerializer)
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def me_view(request):
    """Return the currently authenticated user."""
    return Response(_serialize_user(request.user), status=status.HTTP_200_OK)
