"""
Model-level tests for the Product model.
"""

import pytest

from products.models import Product


@pytest.mark.django_db
class TestProductModel:
    def test_create_product(self):
        p = Product.objects.create(
            product_name="Test Phone",
            product_description="A test phone",
            category="Smartphones",
            tags="5g,camera,performance",
        )
        assert p.pk is not None
        assert str(p) == "Test Phone (Smartphones)"

    def test_tags_list_property(self):
        p = Product(tags="5g,camera, performance , fast-charging")
        assert p.tags_list == ["5g", "camera", "performance", "fast-charging"]

    def test_tags_list_empty(self):
        p = Product(tags="")
        assert p.tags_list == []

    def test_tags_list_single(self):
        p = Product(tags="camera")
        assert p.tags_list == ["camera"]

    def test_default_ordering_by_id(self):
        Product.objects.create(
            product_name="B Phone",
            product_description="Desc",
            category="Smartphones",
            tags="5g",
        )
        Product.objects.create(
            product_name="A Phone",
            product_description="Desc",
            category="Smartphones",
            tags="camera",
        )
        products = list(Product.objects.all())
        assert products[0].id < products[1].id

    def test_str_representation(self):
        p = Product(product_name="iPhone 15", category="Smartphones")
        assert "iPhone 15" in str(p)
        assert "Smartphones" in str(p)
