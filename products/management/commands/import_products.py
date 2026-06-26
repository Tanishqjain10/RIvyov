"""
Management command: import_products

Usage
-----
    python manage.py import_products
    python manage.py import_products --csv /path/to/custom.csv
    python manage.py import_products --clear   # wipe table before import

Behaviour
---------
* Reads the bundled ``products_data.csv`` (shipped with the project) by default.
* Uses ``bulk_create(update_conflicts=True, …)`` so re-running the command is
  idempotent: existing rows are updated, new rows are inserted.
* Logs progress at INFO level and a summary at the end.
"""

import csv
import logging
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from products.models import Product

logger = logging.getLogger(__name__)

# Default CSV path — placed in the project root alongside manage.py
DEFAULT_CSV_PATH = Path(__file__).resolve().parents[5] / "products_data.csv"


class Command(BaseCommand):
    help = "Import products from a CSV file into the database (idempotent)."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--csv",
            dest="csv_path",
            default=str(DEFAULT_CSV_PATH),
            help="Path to the CSV file (default: project root/products_data.csv)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            default=False,
            help="Delete all existing products before importing.",
        )
        parser.add_argument(
            "--batch-size",
            dest="batch_size",
            type=int,
            default=500,
            help="Number of rows per bulk_create batch (default: 500).",
        )

    def handle(self, *args, **options) -> None:
        csv_path = Path(options["csv_path"])

        if not csv_path.exists():
            raise CommandError(
                f"CSV file not found: {csv_path}\n"
                "Place products_data.csv in the project root or pass --csv <path>."
            )

        if options["clear"]:
            count, _ = Product.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Cleared {count} existing products."))

        self.stdout.write(f"Reading {csv_path} …")

        products: list[Product] = []
        skipped = 0
        errors = 0

        with open(csv_path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)

            for line_no, row in enumerate(reader, start=2):  # line 1 = header
                try:
                    product_id = int(row["id"])
                    name = row["product_name"].strip()
                    description = row["product_description"].strip()
                    category = row["category"].strip()
                    tags = row["tags"].strip()

                    if not name or not category:
                        self.stderr.write(
                            self.style.WARNING(f"Line {line_no}: missing name or category — skipped.")
                        )
                        skipped += 1
                        continue

                    products.append(
                        Product(
                            id=product_id,
                            product_name=name,
                            product_description=description,
                            category=category,
                            tags=tags,
                        )
                    )

                except (KeyError, ValueError) as exc:
                    self.stderr.write(
                        self.style.ERROR(f"Line {line_no}: parse error — {exc} — skipped.")
                    )
                    errors += 1

        if not products:
            self.stdout.write(self.style.WARNING("No valid rows to import."))
            return

        batch_size = options["batch_size"]
        inserted = 0
        updated = 0

        for start in range(0, len(products), batch_size):
            batch = products[start : start + batch_size]
            result = Product.objects.bulk_create(
                batch,
                update_conflicts=True,
                update_fields=["product_name", "product_description", "category", "tags"],
                unique_fields=["id"],
            )
            # Django returns the list with pk set for inserts; track counts
            inserted += len([p for p in result if p.pk])
            self.stdout.write(
                f"  … processed {min(start + batch_size, len(products))} / {len(products)} rows"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"\nImport complete: {len(products)} rows processed "
                f"({skipped} skipped, {errors} errors)."
            )
        )
