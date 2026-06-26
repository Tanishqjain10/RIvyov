"""
Product model — mirrors the products_data.csv schema exactly.
"""

from django.db import models


class Product(models.Model):
    """
    A single product record.

    Tags are stored as a comma-separated string matching the raw CSV format.
    The ``tags_list`` property returns them as a Python list for convenience.
    Database indexes on ``category`` and ``tags`` accelerate the search
    ranking queries.
    """

    CATEGORY_CHOICES = [
        ("Smartphones", "Smartphones"),
        ("Chargers", "Chargers"),
        ("Back Covers", "Back Covers"),
    ]

    product_name = models.CharField(max_length=255, db_index=True)
    product_description = models.TextField()
    category = models.CharField(max_length=100, choices=CATEGORY_CHOICES, db_index=True)
    tags = models.TextField(
        help_text="Comma-separated tags, e.g. '5g,camera,performance'",
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "products"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["category"], name="idx_product_category"),
            models.Index(fields=["product_name"], name="idx_product_name"),
        ]
        verbose_name = "Product"
        verbose_name_plural = "Products"

    def __str__(self) -> str:
        return f"{self.product_name} ({self.category})"

    @property
    def tags_list(self) -> list[str]:
        """Return the tags as a cleaned list of strings."""
        if not self.tags:
            return []
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]
