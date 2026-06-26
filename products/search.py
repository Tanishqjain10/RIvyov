"""
Relevance-ranked search engine for the Rivyou product platform.

Ranking tiers (highest → lowest priority)
──────────────────────────────────────────
Tier 1  Products whose *category* contains the query.
        Sub-sort: count of individual tags that also contain the query
        (more matching tags = higher rank within the tier).

Tier 2  Products whose *tags* contain the query but whose category
        does not match.
        Sub-sort: exact tag match (score 0.70) > partial tag match (score 0.55).

Tier 3  Products whose *product_name* or *product_description* contain
        the query, with no category or tag match.
        Sub-sort: name match (0.30) > description-only match (0.15).

Relevance score
───────────────
A float in [0.00, 1.00] that encodes both the tier and the sub-sort
position within that tier.

    Tier 1:  0.80 … 1.00  (base 0.80, +up to 0.20 from tag-match count)
    Tier 2:  0.50 … 0.75  (exact tag 0.70, partial tag 0.55)
    Tier 3:  0.10 … 0.45  (name 0.30, description 0.15)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from django.db.models import Q, QuerySet

if TYPE_CHECKING:
    from products.models import Product

# Maximum tags a product can have (used to normalise the tier-1 sub-score)
_MAX_EXPECTED_TAGS = 10

# Tier score bases
_TIER1_BASE = 0.80
_TIER1_BONUS_RANGE = 0.20  # 0.80 → 1.00

_TIER2_EXACT = 0.70
_TIER2_PARTIAL = 0.55

_TIER3_NAME = 0.30
_TIER3_DESC = 0.15


@dataclass
class RankedProduct:
    """A product augmented with search-ranking metadata."""

    product: "Product"
    relevance_score: float
    rank_reason: str
    matching_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        p = self.product
        return {
            "id": p.id,
            "product_name": p.product_name,
            "product_description": p.product_description,
            "category": p.category,
            "tags": p.tags_list,
            "relevance_score": round(self.relevance_score, 4),
            "rank_reason": self.rank_reason,
        }


def _normalise(text: str) -> str:
    """Lower-case and strip surrounding whitespace."""
    return text.lower().strip()


def _contains(haystack: str, needle: str) -> bool:
    """Case-insensitive substring test."""
    return needle in _normalise(haystack)


def _exact_tag_match(tags_list: list[str], query: str) -> bool:
    """Return True if any tag exactly equals the normalised query."""
    q = _normalise(query)
    return any(_normalise(tag) == q for tag in tags_list)


def _partial_tag_match(tags_list: list[str], query: str) -> bool:
    """Return True if the query appears as a substring in any tag (or vice-versa)."""
    q = _normalise(query)
    return any(q in _normalise(tag) or _normalise(tag) in q for tag in tags_list)


def _count_matching_tags(tags_list: list[str], query: str) -> int:
    """Count how many tags contain the query string (partial match)."""
    q = _normalise(query)
    return sum(1 for tag in tags_list if q in _normalise(tag) or _normalise(tag) in q)


def _tier1_score(matching_tag_count: int) -> float:
    """
    Score for a category-match product.
    More matching tags → score closer to 1.00.
    """
    ratio = min(matching_tag_count / _MAX_EXPECTED_TAGS, 1.0)
    return _TIER1_BASE + _TIER1_BONUS_RANGE * ratio


def _build_reason(tier: int, detail: str) -> str:
    """Human-readable rank_reason string."""
    return {
        1: f"Category match",
        2: f"Tag match ({detail})",
        3: f"{detail} match",
    }[tier]


def search_products(
    query: str,
    *,
    category_filter: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[RankedProduct], int]:
    """
    Execute the three-tier relevance search and return ranked results.

    Parameters
    ----------
    query:
        The raw search string from the user.
    category_filter:
        Optional category to restrict results to (e.g. ``"Smartphones"``).
    limit:
        Maximum number of results to return (page size).
    offset:
        Number of results to skip (for pagination).

    Returns
    -------
    (results, total_count)
        *results* is a list of :class:`RankedProduct` ordered by relevance.
        *total_count* is the total number of ranked results (before pagination).
    """
    from products.models import Product  # local import to avoid circular

    q = _normalise(query)
    if not q:
        return [], 0

    # ── Pull candidate products from the database ─────────────────────────────
    # We want all products that match in *any* tier so we can rank them
    # in Python rather than in SQL (which keeps the ranking logic clean and
    # testable without DB-specific features).
    candidates: QuerySet[Product] = Product.objects.filter(
        Q(category__icontains=q)
        | Q(tags__icontains=q)
        | Q(product_name__icontains=q)
        | Q(product_description__icontains=q)
    )

    if category_filter:
        candidates = candidates.filter(category__iexact=category_filter)

    # Fetch once — avoids N+1 during Python-side scoring
    products = list(candidates)

    # ── Classify and score each product ───────────────────────────────────────
    tier1: list[RankedProduct] = []
    tier2: list[RankedProduct] = []
    tier3: list[RankedProduct] = []

    for product in products:
        tags = product.tags_list
        cat_match = _contains(product.category, q)
        name_match = _contains(product.product_name, q)
        desc_match = _contains(product.product_description, q)

        if cat_match:
            # ── Tier 1: category match ─────────────────────────────────────
            matching_tags = [tag for tag in tags if q in _normalise(tag) or _normalise(tag) in q]
            score = _tier1_score(len(matching_tags))
            tier1.append(
                RankedProduct(
                    product=product,
                    relevance_score=score,
                    rank_reason=_build_reason(1, ""),
                    matching_tags=matching_tags,
                )
            )

        elif _exact_tag_match(tags, q) or _partial_tag_match(tags, q):
            # ── Tier 2: tag match (category didn't match) ──────────────────
            if _exact_tag_match(tags, q):
                score = _TIER2_EXACT
                detail = q
                reason = f"Tag match ({q})"
            else:
                score = _TIER2_PARTIAL
                # find the first partially matching tag for the reason string
                first_match = next(
                    (tag for tag in tags if q in _normalise(tag) or _normalise(tag) in q),
                    q,
                )
                detail = first_match
                reason = f"Tag match ({first_match})"

            tier2.append(
                RankedProduct(
                    product=product,
                    relevance_score=score,
                    rank_reason=reason,
                    matching_tags=[t for t in tags if q in _normalise(t) or _normalise(t) in q],
                )
            )

        elif name_match or desc_match:
            # ── Tier 3: name / description match ──────────────────────────
            if name_match:
                score = _TIER3_NAME
                reason = "Name match"
            else:
                score = _TIER3_DESC
                reason = "Description match"

            tier3.append(
                RankedProduct(
                    product=product,
                    relevance_score=score,
                    rank_reason=reason,
                )
            )

    # ── Sort within each tier ─────────────────────────────────────────────────
    # Tier 1: descending score (higher tag-match count first)
    tier1.sort(key=lambda r: r.relevance_score, reverse=True)

    # Tier 2: exact matches (0.70) before partial (0.55), then by id for stability
    tier2.sort(key=lambda r: (-r.relevance_score, r.product.id))

    # Tier 3: name matches (0.30) before description (0.15), then by id
    tier3.sort(key=lambda r: (-r.relevance_score, r.product.id))

    all_results = tier1 + tier2 + tier3
    total = len(all_results)

    return all_results[offset : offset + limit], total
