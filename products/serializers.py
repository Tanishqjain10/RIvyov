"""
Serializers for the Product model and search responses.
"""

from rest_framework import serializers

from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    """Full product representation for CRUD endpoints."""

    tags = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "product_name",
            "product_description",
            "category",
            "tags",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def get_tags(self, obj: Product) -> list[str]:
        return obj.tags_list


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    """Accepts tags as a list of strings; stores them as CSV."""

    tags = serializers.ListField(
        child=serializers.CharField(max_length=50),
        min_length=1,
        max_length=20,
        help_text="List of tag strings, e.g. ['5g', 'camera']",
    )

    class Meta:
        model = Product
        fields = ("id", "product_name", "product_description", "category", "tags")
        read_only_fields = ("id",)

    def validate_tags(self, value: list[str]) -> str:
        """Convert the incoming list to a comma-separated string."""
        cleaned = [tag.strip().lower() for tag in value if tag.strip()]
        if not cleaned:
            raise serializers.ValidationError("At least one non-empty tag is required.")
        return ",".join(cleaned)

    def validate_category(self, value: str) -> str:
        allowed = {c[0] for c in Product.CATEGORY_CHOICES}
        if value not in allowed:
            raise serializers.ValidationError(
                f"'{value}' is not a valid category. Choose from: {', '.join(sorted(allowed))}."
            )
        return value

    def to_representation(self, instance: Product) -> dict:
        """Return the standard ProductSerializer format after write operations."""
        return ProductSerializer(instance).data


class SearchResultSerializer(serializers.Serializer):
    """Individual item in a search result set."""

    id = serializers.IntegerField()
    product_name = serializers.CharField()
    product_description = serializers.CharField()
    category = serializers.CharField()
    tags = serializers.ListField(child=serializers.CharField())
    relevance_score = serializers.FloatField()
    rank_reason = serializers.CharField()


class SearchResponseSerializer(serializers.Serializer):
    """Top-level envelope returned by the search endpoint."""

    query = serializers.CharField()
    total_results = serializers.IntegerField()
    page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    results = SearchResultSerializer(many=True)
