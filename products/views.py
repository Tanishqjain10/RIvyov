"""
Views for product CRUD and the relevance-ranked search endpoint.
"""

from django.db.models import QuerySet
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response

from .filters import ProductFilter
from .models import Product
from .search import search_products
from .serializers import (
    ProductCreateUpdateSerializer,
    ProductSerializer,
    SearchResponseSerializer,
)


class ProductViewSet(viewsets.ModelViewSet):
    """
    Full CRUD viewset for products.

    list:       GET  /api/products/
    retrieve:   GET  /api/products/{id}/
    create:     POST /api/products/          (admin only)
    update:     PUT  /api/products/{id}/     (admin only)
    partial_update: PATCH /api/products/{id}/(admin only)
    destroy:    DELETE /api/products/{id}/   (admin only)
    search:     GET  /api/products/search/
    by_category:GET  /api/products/category/{category}/
    """

    queryset = Product.objects.all()
    permission_classes = [IsAuthenticated]
    filterset_class = ProductFilter
    filter_backends = [
        filters.OrderingFilter,
    ]
    ordering_fields = ["id", "product_name", "category", "created_at"]
    ordering = ["id"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ProductCreateUpdateSerializer
        return ProductSerializer

    def get_permissions(self):
        """Restrict write operations to admin users."""
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self) -> QuerySet[Product]:
        qs = super().get_queryset()
        # Support ?category= filter directly on list endpoint
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__iexact=category)
        return qs

    @extend_schema(
        summary="List all products",
        description=(
            "Returns a paginated list of all products. "
            "Supports filtering by `category`, `name`, and `tags`."
        ),
        parameters=[
            OpenApiParameter("category", str, description="Filter by category name (case-insensitive)"),
            OpenApiParameter("name", str, description="Filter by product name (partial match)"),
            OpenApiParameter("tags", str, description="Filter by tag content (partial match)"),
            OpenApiParameter("ordering", str, description="Order by field, prefix with - for desc"),
        ],
        tags=["Products"],
    )
    def list(self, request: Request, *args, **kwargs) -> Response:
        return super().list(request, *args, **kwargs)

    @extend_schema(
        summary="Retrieve a product by ID",
        tags=["Products"],
    )
    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(
        summary="Create a new product (admin only)",
        tags=["Products"],
    )
    def create(self, request: Request, *args, **kwargs) -> Response:
        return super().create(request, *args, **kwargs)

    @extend_schema(
        summary="Update a product (admin only)",
        tags=["Products"],
    )
    def update(self, request: Request, *args, **kwargs) -> Response:
        return super().update(request, *args, **kwargs)

    @extend_schema(
        summary="Partially update a product (admin only)",
        tags=["Products"],
    )
    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(
        summary="Delete a product (admin only)",
        tags=["Products"],
    )
    def destroy(self, request: Request, *args, **kwargs) -> Response:
        return super().destroy(request, *args, **kwargs)

    # ── Custom actions ─────────────────────────────────────────────────────────

    @extend_schema(
        summary="Relevance-ranked product search",
        description=(
            "Search products using a three-tier ranking algorithm:\n\n"
            "**Tier 1 (score 0.80–1.00):** Products whose *category* matches the query.\n"
            "Sub-sorted by number of matching tags.\n\n"
            "**Tier 2 (score 0.55–0.70):** Products whose *tags* contain the query "
            "but whose category does not match.\n"
            "Exact tag match scores higher than partial.\n\n"
            "**Tier 3 (score 0.15–0.30):** Products whose *name* or *description* "
            "contains the query.\n\n"
            "All matching is case-insensitive and supports partial matching."
        ),
        parameters=[
            OpenApiParameter("q", str, required=True, description="Search query"),
            OpenApiParameter("limit", int, description="Results per page (default 20)"),
            OpenApiParameter("page", int, description="Page number (default 1)"),
            OpenApiParameter(
                "category_filter",
                str,
                description="Restrict results to a specific category",
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Ranked search results.",
                examples=[
                    OpenApiExample(
                        "Smartphone search",
                        value={
                            "query": "smartphone",
                            "total_results": 430,
                            "page": 1,
                            "page_size": 20,
                            "results": [
                                {
                                    "id": 5,
                                    "product_name": "Samsung Galaxy S24 Variant 3",
                                    "product_description": "High-performance flagship device",
                                    "category": "Smartphones",
                                    "tags": ["5g", "camera", "performance"],
                                    "relevance_score": 0.96,
                                    "rank_reason": "Category match",
                                },
                                {
                                    "id": 450,
                                    "product_name": "USB-C Fast Charger Model 1",
                                    "product_description": "Fast and reliable charging",
                                    "category": "Chargers",
                                    "tags": ["fast-charging", "portable", "Smartphones"],
                                    "relevance_score": 0.70,
                                    "rank_reason": "Tag match (Smartphones)",
                                },
                            ],
                        },
                    )
                ],
            ),
            400: OpenApiResponse(description="Missing or invalid query parameter."),
        },
        tags=["Search"],
    )
    @action(detail=False, methods=["get"], url_path="search")
    def search(self, request: Request) -> Response:
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "missing_query",
                        "message": "The 'q' query parameter is required.",
                        "details": {},
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page = 1

        try:
            limit = max(1, min(100, int(request.query_params.get("limit", 20))))
        except (TypeError, ValueError):
            limit = 20

        category_filter = request.query_params.get("category_filter")
        offset = (page - 1) * limit

        ranked, total = search_products(
            query,
            category_filter=category_filter,
            limit=limit,
            offset=offset,
        )

        return Response(
            {
                "success": True,
                "data": {
                    "query": query,
                    "total_results": total,
                    "page": page,
                    "page_size": limit,
                    "results": [r.to_dict() for r in ranked],
                },
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="List all products in a category",
        parameters=[
            OpenApiParameter(
                "category",
                str,
                location=OpenApiParameter.PATH,
                description="Category name (Smartphones | Chargers | Back Covers)",
            ),
        ],
        tags=["Products"],
    )
    @action(detail=False, methods=["get"], url_path="category/(?P<category>[^/.]+)")
    def by_category(self, request: Request, category: str | None = None) -> Response:
        qs = Product.objects.filter(category__iexact=category)
        if not qs.exists():
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "not_found",
                        "message": f"No products found in category '{category}'.",
                        "details": {},
                    },
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = ProductSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ProductSerializer(qs, many=True)
        return Response({"success": True, "data": serializer.data})
