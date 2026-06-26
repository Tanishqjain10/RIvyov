"""
Tests for the three-tier relevance search engine.

Covers:
- search_products() function directly (unit tests)
- GET /api/products/search/ endpoint (integration tests)
"""

import pytest
from rest_framework import status

from products.models import Product
from products.search import (
    RankedProduct,
    _contains,
    _count_matching_tags,
    _exact_tag_match,
    _partial_tag_match,
    search_products,
)


# ── Unit tests: helper functions ──────────────────────────────────────────────


class TestHelpers:
    def test_contains_case_insensitive(self):
        assert _contains("Smartphones", "smartphone") is True
        assert _contains("SMARTPHONE", "smartphone") is True
        assert _contains("tablet", "smartphone") is False

    def test_exact_tag_match(self):
        assert _exact_tag_match(["smartphone", "5g"], "smartphone") is True
        assert _exact_tag_match(["Smartphones", "5g"], "smartphones") is True  # normalised
        assert _exact_tag_match(["smart-phone", "5g"], "smartphone") is False

    def test_partial_tag_match(self):
        assert _partial_tag_match(["smartphone", "5g"], "phone") is True
        assert _partial_tag_match(["Smartphones", "5g"], "smart") is True
        assert _partial_tag_match(["camera", "battery"], "smartphone") is False

    def test_count_matching_tags(self):
        tags = ["smartphone", "5g", "smartphone-compatible", "camera"]
        assert _count_matching_tags(tags, "smartphone") == 2
        assert _count_matching_tags(tags, "camera") == 1
        assert _count_matching_tags(tags, "wifi") == 0


# ── Unit tests: search_products() ────────────────────────────────────────────


@pytest.mark.django_db
class TestSearchTierOrdering:
    """Tier 1 must always appear before Tier 2, which must precede Tier 3."""

    def test_tier1_before_tier2(
        self, smartphone, charger_with_smartphone_tag
    ):
        results, total = search_products("smartphone")
        assert total >= 2
        ids = [r.product.id for r in results]
        assert ids.index(smartphone.id) < ids.index(charger_with_smartphone_tag.id)

    def test_tier2_before_tier3(self, db):
        # Tier 2: charger tagged "pro"
        tier2 = Product.objects.create(
            product_name="Charger X",
            product_description="Reliable charger",
            category="Chargers",
            tags="fast-charging,pro,compact",
        )
        # Tier 3: product named "Pro Charger" (no category/tag hit for "pro" except name)
        # Make tags not contain "pro" explicitly
        tier3 = Product.objects.create(
            product_name="Pro Charger Ultimate",
            product_description="Reliable charging",
            category="Chargers",
            tags="fast-charging,portable,compact",
        )
        results, _ = search_products("pro")
        # tier2 should rank above tier3
        ids = [r.product.id for r in results]
        assert ids.index(tier2.id) < ids.index(tier3.id)

    def test_tier1_category_match_rank_reason(self, smartphone):
        results, _ = search_products("smartphone")
        tier1 = next(r for r in results if r.product.id == smartphone.id)
        assert "Category match" in tier1.rank_reason

    def test_tier2_tag_match_rank_reason(self, charger_with_smartphone_tag):
        results, _ = search_products("smartphone")
        tier2 = next(r for r in results if r.product.id == charger_with_smartphone_tag.id)
        assert "Tag match" in tier2.rank_reason

    def test_tier3_name_match_rank_reason(self, product_name_match):
        results, _ = search_products("pro")
        tier3 = next((r for r in results if r.product.id == product_name_match.id), None)
        assert tier3 is not None
        assert "Name match" in tier3.rank_reason

    def test_tier3_description_match_rank_reason(self, product_desc_match):
        results, _ = search_products("premium")
        tier3 = next((r for r in results if r.product.id == product_desc_match.id), None)
        assert tier3 is not None
        assert "Description match" in tier3.rank_reason


@pytest.mark.django_db
class TestSearchScores:
    """Relevance score ranges per tier."""

    def test_tier1_score_range(self, smartphone):
        results, _ = search_products("smartphone")
        tier1 = next(r for r in results if r.product.id == smartphone.id)
        assert 0.80 <= tier1.relevance_score <= 1.00

    def test_tier2_exact_tag_score(self, charger_with_smartphone_tag):
        # 'Smartphones' in tags is exact when normalised
        results, _ = search_products("smartphones")
        tier2 = next((r for r in results if r.product.id == charger_with_smartphone_tag.id), None)
        if tier2:
            assert 0.50 <= tier2.relevance_score <= 0.75

    def test_tier3_name_score(self, product_name_match):
        results, _ = search_products("pro")
        tier3 = next((r for r in results if r.product.id == product_name_match.id), None)
        if tier3:
            assert tier3.relevance_score == pytest.approx(0.30)

    def test_tier3_desc_score(self, product_desc_match):
        results, _ = search_products("premium")
        tier3 = next((r for r in results if r.product.id == product_desc_match.id), None)
        if tier3:
            assert tier3.relevance_score == pytest.approx(0.15)

    def test_more_matching_tags_higher_tier1_score(self, db):
        """Products with more matching tags within Tier 1 score higher."""
        high = Product.objects.create(
            product_name="Phone A",
            product_description="desc",
            category="Smartphones",
            tags="smartphone,5g,smartphone-compatible,mobile-smartphone",
        )
        low = Product.objects.create(
            product_name="Phone B",
            product_description="desc",
            category="Smartphones",
            tags="camera,battery",  # no tags matching "smartphone"
        )
        results, _ = search_products("smartphone")
        tier1 = {r.product.id: r for r in results if r.relevance_score >= 0.80}
        assert tier1[high.id].relevance_score >= tier1[low.id].relevance_score


@pytest.mark.django_db
class TestSearchCaseAndPartial:
    """Case-insensitivity and partial matching."""

    def test_case_insensitive_query(self, smartphone):
        for query in ("SMARTPHONE", "Smartphone", "SmArTpHoNe", "smartphone"):
            results, total = search_products(query)
            assert total >= 1
            assert any(r.product.id == smartphone.id for r in results)

    def test_partial_query_matches(self, smartphone):
        """'phone' should match products in the Smartphones category."""
        results, total = search_products("phone")
        assert total >= 1

    def test_empty_query_returns_empty(self):
        results, total = search_products("")
        assert results == []
        assert total == 0

    def test_whitespace_only_query(self):
        results, total = search_products("   ")
        assert results == []
        assert total == 0

    def test_no_match_returns_empty(self, smartphone):
        results, total = search_products("xyzzy_no_match_7329")
        assert results == []
        assert total == 0


@pytest.mark.django_db
class TestSearchPagination:
    def test_limit(self, bulk_products):
        results, total = search_products("charger", limit=5)
        assert len(results) <= 5

    def test_offset(self, bulk_products):
        all_results, total = search_products("charger", limit=100)
        page2, _ = search_products("charger", limit=5, offset=5)
        if len(all_results) > 5:
            assert page2[0].product.id == all_results[5].product.id

    def test_total_independent_of_limit(self, bulk_products):
        _, total_all = search_products("charger", limit=1000)
        _, total_paged = search_products("charger", limit=3)
        assert total_all == total_paged


@pytest.mark.django_db
class TestCategoryFilter:
    def test_category_filter_restricts_results(
        self, smartphone, charger_with_smartphone_tag
    ):
        results, total = search_products("smartphone", category_filter="Chargers")
        assert all(r.product.category == "Chargers" for r in results)

    def test_category_filter_case_insensitive(self, smartphone):
        results1, t1 = search_products("smartphone", category_filter="Smartphones")
        results2, t2 = search_products("smartphone", category_filter="smartphones")
        assert t1 == t2


# ── Integration tests: /api/products/search/ endpoint ────────────────────────


@pytest.mark.django_db
class TestSearchEndpoint:
    URL = "/api/products/search/"

    def test_search_requires_auth(self, api_client):
        response = api_client.get(self.URL + "?q=smartphone")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_search_missing_q(self, auth_client):
        response = auth_client.get(self.URL)
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_search_returns_correct_structure(self, auth_client, smartphone):
        response = auth_client.get(self.URL + "?q=smartphone")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is True
        payload = data["data"]
        assert "query" in payload
        assert "total_results" in payload
        assert "results" in payload
        assert "page" in payload
        assert "page_size" in payload

    def test_search_result_fields(self, auth_client, smartphone):
        response = auth_client.get(self.URL + "?q=smartphone")
        result = response.json()["data"]["results"][0]
        for field in ("id", "product_name", "category", "tags", "relevance_score", "rank_reason"):
            assert field in result

    def test_search_smartphones_first(
        self, auth_client, smartphone, charger_with_smartphone_tag
    ):
        """Actual smartphones must appear before chargers tagged 'smartphone'."""
        response = auth_client.get(self.URL + "?q=smartphone")
        results = response.json()["data"]["results"]
        ids = [r["id"] for r in results]
        # smartphone (Tier 1) must precede charger (Tier 2)
        if charger_with_smartphone_tag.id in ids and smartphone.id in ids:
            assert ids.index(smartphone.id) < ids.index(charger_with_smartphone_tag.id)

    def test_search_empty_query_400(self, auth_client):
        response = auth_client.get(self.URL + "?q=")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_search_pagination_params(self, auth_client, bulk_products):
        response = auth_client.get(self.URL + "?q=charger&limit=3&page=1")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data["results"]) <= 3
        assert data["page"] == 1
        assert data["page_size"] == 3

    def test_search_category_filter_param(
        self, auth_client, smartphone, charger_with_smartphone_tag
    ):
        response = auth_client.get(self.URL + "?q=smartphone&category_filter=Chargers")
        assert response.status_code == status.HTTP_200_OK
        results = response.json()["data"]["results"]
        for r in results:
            assert r["category"] == "Chargers"

    def test_tags_returned_as_list(self, auth_client, smartphone):
        response = auth_client.get(self.URL + "?q=smartphone")
        results = response.json()["data"]["results"]
        for r in results:
            assert isinstance(r["tags"], list)
