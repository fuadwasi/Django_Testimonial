from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .serializers import (
    CsrfSerializer,
    DetailSerializer,
    HealthSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()


def _serialize_user(user):
    return {
        'id': user.pk,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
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
    """Register a user using Django's built-in User model and password validators."""
    username = (request.data.get('username') or '').strip()
    email = (request.data.get('email') or '').strip()
    password = request.data.get('password') or ''

    if not username or not password:
        return Response(
            {'detail': 'Username and password are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if User.objects.filter(username=username).exists():
        return Response(
            {'detail': 'A user with that username already exists.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    candidate = User(username=username, email=email)
    try:
        validate_password(password, user=candidate)
    except DjangoValidationError as exc:
        return Response({'detail': list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.create_user(username=username, email=email, password=password)
    login(request, user)
    return Response(_serialize_user(user), status=status.HTTP_201_CREATED)


@extend_schema(request=LoginSerializer, responses=UserSerializer)
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    """Authenticate and start a Django session using built-in authentication."""
    username = (request.data.get('username') or '').strip()
    password = request.data.get('password') or ''
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {'detail': 'Invalid username or password.'},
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
