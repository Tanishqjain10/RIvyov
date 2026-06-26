"""
Django-filter FilterSet for the Product list endpoint.
"""

import django_filters

from .models import Product


class ProductFilter(django_filters.FilterSet):
    """Filters available on the /api/products/ list endpoint."""

    category = django_filters.CharFilter(lookup_expr="iexact")
    name = django_filters.CharFilter(field_name="product_name", lookup_expr="icontains")
    tags = django_filters.CharFilter(field_name="tags", lookup_expr="icontains")

    class Meta:
        model = Product
        fields = ["category", "name", "tags"]
