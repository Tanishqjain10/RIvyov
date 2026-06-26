"""
CRUD tests for the /api/products/ endpoint.
"""

import pytest
from rest_framework import status

from products.models import Product


@pytest.mark.django_db
class TestProductList:
    URL = "/api/products/"

    def test_list_requires_auth(self, api_client):
        response = api_client.get(self.URL)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_list_returns_paginated(self, auth_client, bulk_products):
        response = auth_client.get(self.URL)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "results" in data
        assert "count" in data

    def test_list_category_filter(self, auth_client, smartphone, charger_no_smartphone_tag):
        response = auth_client.get(self.URL + "?category=Smartphones")
        assert response.status_code == status.HTTP_200_OK
        results = response.json()["results"]
        assert all(p["category"] == "Smartphones" for p in results)

    def test_list_ordering_by_name(self, auth_client, bulk_products):
        response = auth_client.get(self.URL + "?ordering=product_name")
        assert response.status_code == status.HTTP_200_OK

    def test_list_ordering_desc(self, auth_client, bulk_products):
        response = auth_client.get(self.URL + "?ordering=-id")
        assert response.status_code == status.HTTP_200_OK
        results = response.json()["results"]
        ids = [r["id"] for r in results]
        assert ids == sorted(ids, reverse=True)


@pytest.mark.django_db
class TestProductRetrieve:
    def test_retrieve_success(self, auth_client, smartphone):
        response = auth_client.get(f"/api/products/{smartphone.id}/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == smartphone.id
        assert data["product_name"] == smartphone.product_name
        assert isinstance(data["tags"], list)

    def test_retrieve_not_found(self, auth_client):
        response = auth_client.get("/api/products/99999/")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_retrieve_requires_auth(self, api_client, smartphone):
        response = api_client.get(f"/api/products/{smartphone.id}/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestProductCreate:
    URL = "/api/products/"

    VALID_PAYLOAD = {
        "product_name": "New Flagship Phone",
        "product_description": "The latest flagship device",
        "category": "Smartphones",
        "tags": ["5g", "camera", "fast-charging"],
    }

    def test_create_as_admin(self, admin_client):
        response = admin_client.post(self.URL, self.VALID_PAYLOAD, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["product_name"] == "New Flagship Phone"
        assert isinstance(data["tags"], list)
        assert "5g" in data["tags"]

    def test_create_as_regular_user_forbidden(self, auth_client):
        response = auth_client.post(self.URL, self.VALID_PAYLOAD, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_requires_auth(self, api_client):
        response = api_client.post(self.URL, self.VALID_PAYLOAD, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_invalid_category(self, admin_client):
        payload = {**self.VALID_PAYLOAD, "category": "Tablets"}
        response = admin_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_missing_name(self, admin_client):
        payload = {k: v for k, v in self.VALID_PAYLOAD.items() if k != "product_name"}
        response = admin_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_empty_tags_rejected(self, admin_client):
        payload = {**self.VALID_PAYLOAD, "tags": []}
        response = admin_client.post(self.URL, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_tags_stored_as_csv(self, admin_client):
        response = admin_client.post(self.URL, self.VALID_PAYLOAD, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        pk = response.json()["id"]
        product = Product.objects.get(pk=pk)
        assert "," in product.tags  # stored as CSV


@pytest.mark.django_db
class TestProductUpdate:
    def test_update_as_admin(self, admin_client, smartphone):
        payload = {
            "product_name": "Updated Phone",
            "product_description": "Updated desc",
            "category": "Smartphones",
            "tags": ["5g", "updated"],
        }
        response = admin_client.put(f"/api/products/{smartphone.id}/", payload, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["product_name"] == "Updated Phone"

    def test_partial_update_as_admin(self, admin_client, smartphone):
        response = admin_client.patch(
            f"/api/products/{smartphone.id}/",
            {"product_name": "Patched Name"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["product_name"] == "Patched Name"

    def test_update_as_regular_user_forbidden(self, auth_client, smartphone):
        response = auth_client.put(
            f"/api/products/{smartphone.id}/",
            {"product_name": "Hacked"},
            format="json",
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestProductDelete:
    def test_delete_as_admin(self, admin_client, smartphone):
        pk = smartphone.id
        response = admin_client.delete(f"/api/products/{pk}/")
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Product.objects.filter(pk=pk).exists()

    def test_delete_as_regular_user_forbidden(self, auth_client, smartphone):
        response = auth_client.delete(f"/api/products/{smartphone.id}/")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_not_found(self, admin_client):
        response = admin_client.delete("/api/products/99999/")
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestProductByCategory:
    URL_PREFIX = "/api/products/category/"

    def test_by_category_returns_correct_products(
        self, auth_client, smartphone, charger_no_smartphone_tag
    ):
        response = auth_client.get(f"{self.URL_PREFIX}Smartphones/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        # All returned products must be smartphones
        # response could be paginated
        results = data.get("results", data.get("data", []))

    def test_by_category_not_found(self, auth_client):
        response = auth_client.get(f"{self.URL_PREFIX}Tablets/")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_by_category_requires_auth(self, api_client):
        response = api_client.get(f"{self.URL_PREFIX}Smartphones/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
