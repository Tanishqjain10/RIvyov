"""
Serializers for user registration, login, and token customisation.
"""

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken


class RegisterSerializer(serializers.ModelSerializer):
    """Validate and create a new user account."""

    password = serializers.CharField(
        write_only=True,
        required=True,
        min_length=8,
        validators=[validate_password],
        style={"input_type": "password"},
    )
    token = serializers.SerializerMethodField(read_only=True)
    refresh = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "token", "refresh")
        extra_kwargs = {
            "email": {"required": True},
        }

    def validate_email(self, value: str) -> str:
        """Ensure email addresses are unique."""
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    def validate_username(self, value: str) -> str:
        """Ensure usernames are unique (case-insensitive)."""
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def create(self, validated_data: dict) -> User:
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )
        return user

    def get_token(self, obj: User) -> str:
        return str(RefreshToken.for_user(obj).access_token)

    def get_refresh(self, obj: User) -> str:
        return str(RefreshToken.for_user(obj))


class LoginSerializer(serializers.Serializer):
    """Validate credentials and return JWT tokens."""

    username = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={"input_type": "password"},
    )

    def validate(self, attrs: dict) -> dict:
        username = attrs.get("username")
        password = attrs.get("password")

        user = authenticate(
            request=self.context.get("request"),
            username=username,
            password=password,
        )

        if not user:
            raise serializers.ValidationError(
                {"detail": "Invalid credentials. Please try again."},
                code="authentication_failed",
            )

        if not user.is_active:
            raise serializers.ValidationError(
                {"detail": "This account has been deactivated."},
                code="account_disabled",
            )

        attrs["user"] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    """Read-only representation of a user (returned in login response)."""

    class Meta:
        model = User
        fields = ("id", "username", "email")
        read_only_fields = ("id", "username", "email")


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Extend the default JWT payload with username."""

    @classmethod
    def get_token(cls, user: User):  # type: ignore[override]
        token = super().get_token(user)
        token["username"] = user.username
        token["email"] = user.email
        return token


class LogoutSerializer(serializers.Serializer):
    """Accept and blacklist a refresh token."""

    refresh = serializers.CharField(required=True)
