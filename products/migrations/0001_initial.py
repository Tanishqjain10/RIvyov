"""Initial migration — creates the products table with indexes."""

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies: list = []

    operations = [
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("product_name", models.CharField(db_index=True, max_length=255)),
                ("product_description", models.TextField()),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("Smartphones", "Smartphones"),
                            ("Chargers", "Chargers"),
                            ("Back Covers", "Back Covers"),
                        ],
                        db_index=True,
                        max_length=100,
                    ),
                ),
                (
                    "tags",
                    models.TextField(
                        db_index=True,
                        help_text="Comma-separated tags, e.g. '5g,camera,performance'",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Product",
                "verbose_name_plural": "Products",
                "db_table": "products",
                "ordering": ["id"],
            },
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["category"], name="idx_product_category"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["product_name"], name="idx_product_name"),
        ),
    ]
