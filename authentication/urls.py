"""URL patterns for the authentication app."""

from django.urls import path

from .views import LoginView, LogoutView, RegisterView, TokenRefreshAPIView

urlpatterns = [
    path("register", RegisterView.as_view(), name="auth-register"),
    path("login", LoginView.as_view(), name="auth-login"),
    path("logout", LogoutView.as_view(), name="auth-logout"),
    path("token/refresh", TokenRefreshAPIView.as_view(), name="token-refresh"),
]
