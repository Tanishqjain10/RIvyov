"""
Shared pytest fixtures for the Rivyou test suite.
"""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from products.models import Product


# ── Database fixtures ─────────────────────────────────────────────────────────


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def create_user(db):
    """Factory fixture: create and return a regular user."""

    def _create(username="testuser", password="Str0ng!Pass", email="test@example.com", **kwargs):
        user = User.objects.create_user(
            username=username, password=password, email=email, **kwargs
        )
        return user

    return _create


@pytest.fixture
def user(create_user):
    return create_user()


@pytest.fixture
def admin_user(create_user):
    return create_user(
        username="admin",
        password="Adm1n!Pass",
        email="admin@example.com",
        is_staff=True,
        is_superuser=True,
    )


@pytest.fixture
def auth_client(user) -> APIClient:
    """API client pre-authenticated as a regular user."""
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def admin_client(admin_user) -> APIClient:
    """API client pre-authenticated as an admin user."""
    client = APIClient()
    refresh = RefreshToken.for_user(admin_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


# ── Product fixtures ───────────────────────────────────────────────────────────


@pytest.fixture
def smartphone(db) -> Product:
    return Product.objects.create(
        product_name="iPhone 15 Pro",
        product_description="High-performance flagship smartphone",
        category="Smartphones",
        tags="5g,camera,performance,smartphone",
    )


@pytest.fixture
def charger_with_smartphone_tag(db) -> Product:
    return Product.objects.create(
        product_name="USB-C Fast Charger",
        product_description="Fast and reliable charging solution",
        category="Chargers",
        tags="fast-charging,portable,Smartphones,compatible",
    )


@pytest.fixture
def charger_no_smartphone_tag(db) -> Product:
    return Product.objects.create(
        product_name="Wireless Charger Pad",
        product_description="Efficient wireless charging",
        category="Chargers",
        tags="wireless,fast-charging,portable",
    )


@pytest.fixture
def back_cover_with_smartphone_tag(db) -> Product:
    return Product.objects.create(
        product_name="Clear Back Cover",
        product_description="Protective transparent cover",
        category="Back Covers",
        tags="protective,transparent,Smartphones,slim",
    )


@pytest.fixture
def product_name_match(db) -> Product:
    """Product that matches only on name (no category/tag match for 'pro')."""
    return Product.objects.create(
        product_name="Pro Max Charger",
        product_description="Standard charging unit",
        category="Chargers",
        tags="fast-charging,compact",
    )


@pytest.fixture
def product_desc_match(db) -> Product:
    """Product that matches only on description."""
    return Product.objects.create(
        product_name="Basic Charger",
        product_description="A premium quality charging device",
        category="Chargers",
        tags="compact,safe",
    )


@pytest.fixture
def bulk_products(db) -> list[Product]:
    """Create a batch of 10 smartphones and 10 chargers."""
    products = []
    for i in range(10):
        products.append(
            Product(
                product_name=f"Smartphone Model {i}",
                product_description="Flagship smartphone device",
                category="Smartphones",
                tags=f"5g,camera,performance",
            )
        )
    for i in range(10):
        products.append(
            Product(
                product_name=f"Charger Model {i}",
                product_description="Fast charger",
                category="Chargers",
                tags=f"fast-charging,portable,Smartphones",
            )
        )
    Product.objects.bulk_create(products)
    return list(Product.objects.all())
