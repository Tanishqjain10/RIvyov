"""
Authentication views: register, login, logout, token refresh.
"""

from django.contrib.auth.models import User
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserSerializer,
)


class RegisterView(APIView):
    """Create a new user account and return JWT tokens."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: OpenApiResponse(
                description="User registered successfully.",
                examples=[
                    OpenApiExample(
                        "Success",
                        value={
                            "success": True,
                            "data": {
                                "id": 1,
                                "username": "johndoe",
                                "email": "john@example.com",
                                "token": "<access_jwt>",
                                "refresh": "<refresh_jwt>",
                            },
                        },
                    )
                ],
            ),
            400: OpenApiResponse(description="Validation error."),
        },
        summary="Register a new user",
        description=(
            "Creates a new user account. Returns JWT access and refresh tokens "
            "immediately so the client does not need a separate login step."
        ),
        tags=["Authentication"],
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"success": True, "data": serializer.data},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate and return JWT tokens."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: OpenApiResponse(
                description="Login successful.",
                examples=[
                    OpenApiExample(
                        "Success",
                        value={
                            "success": True,
                            "data": {
                                "token": "<access_jwt>",
                                "refresh": "<refresh_jwt>",
                                "user": {"id": 1, "username": "johndoe", "email": "john@example.com"},
                            },
                        },
                    )
                ],
            ),
            401: OpenApiResponse(description="Invalid credentials."),
        },
        summary="Login and obtain JWT tokens",
        tags=["Authentication"],
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        user: User = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "success": True,
                "data": {
                    "token": str(refresh.access_token),
                    "refresh": str(refresh),
                    "user": UserSerializer(user).data,
                },
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Blacklist the provided refresh token."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=LogoutSerializer,
        responses={
            200: OpenApiResponse(description="Logged out successfully."),
            400: OpenApiResponse(description="Invalid or expired token."),
        },
        summary="Logout and invalidate refresh token",
        description=(
            "Adds the provided refresh token to the blacklist so it cannot "
            "be used to generate new access tokens."
        ),
        tags=["Authentication"],
    )
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError as exc:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_token",
                        "message": "The provided refresh token is invalid or has already been blacklisted.",
                        "details": str(exc),
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"success": True, "message": "Logged out successfully."},
            status=status.HTTP_200_OK,
        )


class TokenRefreshAPIView(TokenRefreshView):
    """Refresh an access token using a valid refresh token."""

    @extend_schema(
        summary="Refresh access token",
        tags=["Authentication"],
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        return super().post(request, *args, **kwargs)
