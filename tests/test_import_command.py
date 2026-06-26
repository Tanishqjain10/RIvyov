"""
Tests for the import_products management command.
"""

import csv
import os
import tempfile

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from products.models import Product


@pytest.mark.django_db
class TestImportProductsCommand:
    def _create_csv(self, rows: list[dict], tmpdir: str) -> str:
        """Write a temporary CSV and return its path."""
        path = os.path.join(tmpdir, "test_products.csv")
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "product_name", "product_description", "category", "tags"],
            )
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_basic_import(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            rows = [
                {
                    "id": 1,
                    "product_name": "Test Phone",
                    "product_description": "A test phone",
                    "category": "Smartphones",
                    "tags": "5g,camera",
                },
                {
                    "id": 2,
                    "product_name": "Test Charger",
                    "product_description": "A test charger",
                    "category": "Chargers",
                    "tags": "fast-charging",
                },
            ]
            path = self._create_csv(rows, tmpdir)
            call_command("import_products", csv=path)

        assert Product.objects.count() == 2
        phone = Product.objects.get(id=1)
        assert phone.product_name == "Test Phone"
        assert phone.category == "Smartphones"
        assert "5g" in phone.tags_list

    def test_idempotent_reimport(self):
        """Running import twice should not create duplicates."""
        with tempfile.TemporaryDirectory() as tmpdir:
            rows = [
                {
                    "id": 1,
                    "product_name": "Phone",
                    "product_description": "Desc",
                    "category": "Smartphones",
                    "tags": "5g",
                }
            ]
            path = self._create_csv(rows, tmpdir)
            call_command("import_products", csv=path)
            call_command("import_products", csv=path)

        assert Product.objects.count() == 1

    def test_clear_flag(self):
        """--clear should wipe existing data before importing."""
        Product.objects.create(
            product_name="Old Product",
            product_description="Old",
            category="Chargers",
            tags="old",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            rows = [
                {
                    "id": 99,
                    "product_name": "New Product",
                    "product_description": "New",
                    "category": "Smartphones",
                    "tags": "new",
                }
            ]
            path = self._create_csv(rows, tmpdir)
            call_command("import_products", csv=path, clear=True)

        assert Product.objects.count() == 1
        assert Product.objects.filter(product_name="New Product").exists()

    def test_missing_csv_raises_error(self):
        with pytest.raises(CommandError):
            call_command("import_products", csv="/nonexistent/path/file.csv")

    def test_update_on_reimport(self):
        """When re-importing, existing records should be updated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            rows = [
                {
                    "id": 1,
                    "product_name": "Original Name",
                    "product_description": "Desc",
                    "category": "Smartphones",
                    "tags": "5g",
                }
            ]
            path = self._create_csv(rows, tmpdir)
            call_command("import_products", csv=path)

            # Update the row and re-import
            rows[0]["product_name"] = "Updated Name"
            path2 = self._create_csv(rows, tmpdir)
            # Write to same path
            with open(path, "w", newline="") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["id", "product_name", "product_description", "category", "tags"],
                )
                writer.writeheader()
                writer.writerows(rows)
            call_command("import_products", csv=path)

        assert Product.objects.get(id=1).product_name == "Updated Name"

    def test_batch_size_option(self):
        """Custom batch size should still import all rows."""
        with tempfile.TemporaryDirectory() as tmpdir:
            rows = [
                {
                    "id": i,
                    "product_name": f"Product {i}",
                    "product_description": "Desc",
                    "category": "Chargers",
                    "tags": "compact",
                }
                for i in range(1, 26)  # 25 products, batch_size=10
            ]
            path = self._create_csv(rows, tmpdir)
            call_command("import_products", csv=path, batch_size=10)

        assert Product.objects.count() == 25
