"""
Tests for the authentication endpoints: register, login, logout, token refresh.
"""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken


@pytest.mark.django_db
class TestRegister:
    """POST /api/auth/register"""

    URL = "/api/auth/register"

    def test_register_success(self, api_client):
        payload = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "Str0ng!Pass99",
        }
        response = api_client.post(self.URL, payload, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["success"] is True
        assert "token" in data["data"]
        assert "refresh" in data["data"]
        assert data["data"]["username"] == "newuser"
        assert User.objects.filter(username="newuser").exists()

    def test_register_missing_email(self, api_client):
        payload = {"username": "user2", "password": "Str0ng!Pass99"}
        response = api_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_weak_password(self, api_client):
        payload = {
            "username": "user3",
            "email": "user3@example.com",
            "password": "123",
        }
        response = api_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_duplicate_username(self, api_client, user):
        payload = {
            "username": user.username,
            "email": "other@example.com",
            "password": "Str0ng!Pass99",
        }
        response = api_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_duplicate_email(self, api_client, user):
        payload = {
            "username": "differentname",
            "email": user.email,
            "password": "Str0ng!Pass99",
        }
        response = api_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_invalid_email_format(self, api_client):
        payload = {
            "username": "user4",
            "email": "not-an-email",
            "password": "Str0ng!Pass99",
        }
        response = api_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_password_is_hashed(self, api_client):
        payload = {
            "username": "hashtest",
            "email": "hash@example.com",
            "password": "Str0ng!Pass99",
        }
        api_client.post(self.URL, payload, format="json")
        user = User.objects.get(username="hashtest")
        assert user.password != "Str0ng!Pass99"
        assert user.check_password("Str0ng!Pass99")


@pytest.mark.django_db
class TestLogin:
    """POST /api/auth/login"""

    URL = "/api/auth/login"

    def test_login_success(self, api_client, user):
        response = api_client.post(
            self.URL,
            {"username": user.username, "password": "Str0ng!Pass"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is True
        assert "token" in data["data"]
        assert "refresh" in data["data"]
        assert data["data"]["user"]["username"] == user.username

    def test_login_wrong_password(self, api_client, user):
        response = api_client.post(
            self.URL,
            {"username": user.username, "password": "wrongpass"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_nonexistent_user(self, api_client):
        response = api_client.post(
            self.URL,
            {"username": "ghost", "password": "whatever123"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_missing_fields(self, api_client):
        response = api_client.post(self.URL, {"username": "only"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLogout:
    """POST /api/auth/logout"""

    URL = "/api/auth/logout"

    def test_logout_success(self, auth_client, user):
        refresh = str(RefreshToken.for_user(user))
        response = auth_client.post(self.URL, {"refresh": refresh}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["success"] is True

    def test_logout_invalid_token(self, auth_client):
        response = auth_client.post(self.URL, {"refresh": "not.a.token"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_logout_unauthenticated(self, api_client, user):
        refresh = str(RefreshToken.for_user(user))
        response = api_client.post(self.URL, {"refresh": refresh}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout_blacklists_token(self, auth_client, user):
        """After logout, using the same refresh token should fail."""
        refresh = RefreshToken.for_user(user)
        refresh_str = str(refresh)
        auth_client.post(self.URL, {"refresh": refresh_str}, format="json")
        # Second logout with same token must fail
        response = auth_client.post(self.URL, {"refresh": refresh_str}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestProtectedEndpoints:
    """Ensure protected endpoints reject unauthenticated requests."""

    def test_products_list_requires_auth(self, api_client):
        response = api_client.get("/api/products/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_products_search_requires_auth(self, api_client):
        response = api_client.get("/api/products/search/?q=test")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_product_detail_requires_auth(self, api_client, smartphone):
        response = api_client.get(f"/api/products/{smartphone.id}/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_invalid_jwt_rejected(self, api_client):
        api_client.credentials(HTTP_AUTHORIZATION="Bearer invalid.jwt.token")
        response = api_client.get("/api/products/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
