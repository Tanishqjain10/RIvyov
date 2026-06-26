# Rivyou Product Search Platform

A production-quality Django REST API for relevance-ranked product discovery.
Built as a backend engineering assignment demonstrating JWT authentication,
a custom three-tier search ranking algorithm, PostgreSQL-backed CRUD, and
comprehensive test coverage.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Architecture](#architecture)
3. [Tech Stack](#tech-stack)
4. [Quick Start with Docker](#quick-start-with-docker)
5. [Local Development Setup](#local-development-setup)
6. [Environment Variables](#environment-variables)
7. [Database Migration](#database-migration)
8. [CSV Import](#csv-import)
9. [Running the Server](#running-the-server)
10. [API Documentation (Swagger)](#api-documentation-swagger)
11. [Authentication](#authentication)
12. [Search Algorithm](#search-algorithm)
13. [API Reference](#api-reference)
14. [Running Tests](#running-tests)
15. [Project Structure](#project-structure)
16. [Deployment](#deployment)

---

## Project Overview

Rivyou solves a common e-commerce search problem: users search for "smartphone"
but the catalogue has chargers and cases tagged "smartphone" for marketing
purposes. The API returns **actual smartphones first**, demoting tagged-but-not-
category products to a lower relevance tier.

**Key capabilities:**
- JWT authentication with 7-day tokens and refresh/blacklist support
- Three-tier relevance search: Category → Tag → Name/Description
- Full CRUD with admin-only write permissions
- Paginated product listing with filtering and ordering
- Bulk CSV import (idempotent, conflict-aware)
- OpenAPI 3.0 documentation via Swagger UI

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Django Application                │
│                                                     │
│  ┌──────────────┐   ┌──────────────────────────┐   │
│  │ authentication│   │        products           │   │
│  │              │   │                          │   │
│  │  register    │   │  ProductViewSet (CRUD)   │   │
│  │  login       │   │  search()  ← core logic  │   │
│  │  logout      │   │  by_category()           │   │
│  │  refresh     │   │  import_products cmd     │   │
│  └──────────────┘   └──────────────────────────┘   │
│                                                     │
│  ┌─────────────────────────────────────────────┐   │
│  │  config/  settings · urls · exceptions      │   │
│  └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
            │                      │
    ┌───────┴──────┐     ┌────────┴────────┐
    │  PostgreSQL  │     │   JWT Blacklist  │
    │   (primary)  │     │   (simplejwt)   │
    └──────────────┘     └─────────────────┘
```

**Search ranking (products/search.py):**
```
Query → Candidate fetch (single DB query with OR filter)
      → Python-side classification into 3 tiers
      → Intra-tier sorting
      → Pagination slice
      → Response
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.12 |
| Framework | Django 5.0, Django REST Framework 3.15 |
| Database | PostgreSQL 16 |
| Auth | djangorestframework-simplejwt 5.3 |
| Docs | drf-spectacular (OpenAPI 3.0 / Swagger) |
| Filtering | django-filter |
| Testing | pytest, pytest-django, pytest-cov |
| Containers | Docker, Docker Compose |

---

## Quick Start with Docker

**Prerequisites:** Docker Desktop installed and running.

```bash
# 1. Clone the repository
git clone <repo-url>
cd rivyou

# 2. Copy environment file
cp .env.example .env
# Edit .env — change SECRET_KEY for production!

# 3. Place the CSV in the project root
cp /path/to/products_data.csv .

# 4. Build and start all services
docker compose up --build

# The startup sequence automatically:
#   - Runs database migrations
#   - Imports products_data.csv
#   - Starts the development server on port 8000
```

Open http://localhost:8000/api/docs/ for Swagger UI.

---

## Local Development Setup

```bash
# 1. Create a virtual environment
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env — set DB_HOST=localhost and your local PostgreSQL credentials

# 4. Create PostgreSQL database
psql -U postgres -c "CREATE USER rivyou_user WITH PASSWORD 'rivyou_password';"
psql -U postgres -c "CREATE DATABASE rivyou_db OWNER rivyou_user;"

# 5. Run migrations
python manage.py migrate

# 6. Import products
python manage.py import_products

# 7. Start the server
python manage.py runserver
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | *insecure default* | Django secret key — **change in production** |
| `DEBUG` | `True` | Set to `False` in production |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hostnames |
| `DB_NAME` | `rivyou_db` | PostgreSQL database name |
| `DB_USER` | `rivyou_user` | PostgreSQL username |
| `DB_PASSWORD` | `rivyou_password` | PostgreSQL password |
| `DB_HOST` | `db` (Docker) / `localhost` | PostgreSQL host |
| `DB_PORT` | `5432` | PostgreSQL port |
| `JWT_ACCESS_TOKEN_LIFETIME_DAYS` | `7` | Access token validity in days |
| `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | `30` | Refresh token validity in days |

---

## Database Migration

```bash
# Apply all migrations
python manage.py migrate

# Create new migrations after model changes
python manage.py makemigrations
```

---

## CSV Import

```bash
# Default: reads products_data.csv from the project root
python manage.py import_products

# Custom path
python manage.py import_products --csv /path/to/custom.csv

# Wipe existing data first
python manage.py import_products --clear

# Custom batch size (default 500)
python manage.py import_products --batch-size 200
```

The command is **idempotent**: re-running it updates existing rows without
creating duplicates (uses `bulk_create(update_conflicts=True)`).

---

## Running the Server

```bash
# Development server
python manage.py runserver

# On a specific port
python manage.py runserver 0.0.0.0:8080
```

---

## API Documentation (Swagger)

| URL | Description |
|-----|-------------|
| http://localhost:8000/api/docs/ | Swagger UI (interactive) |
| http://localhost:8000/api/redoc/ | ReDoc (read-only) |
| http://localhost:8000/api/schema/ | OpenAPI 3.0 JSON schema |

To authenticate in Swagger:
1. Call `POST /api/auth/login` to get a token
2. Click **Authorize** → paste `Bearer <your_token>`

---

## Authentication

### Register
```http
POST /api/auth/register
Content-Type: application/json

{
  "username": "johndoe",
  "email": "john@example.com",
  "password": "Str0ng!Pass"
}
```
Response `201`:
```json
{
  "success": true,
  "data": {
    "id": 1,
    "username": "johndoe",
    "email": "john@example.com",
    "token": "<access_jwt>",
    "refresh": "<refresh_jwt>"
  }
}
```

### Login
```http
POST /api/auth/login
Content-Type: application/json

{"username": "johndoe", "password": "Str0ng!Pass"}
```
Response `200`:
```json
{
  "success": true,
  "data": {
    "token": "<access_jwt>",
    "refresh": "<refresh_jwt>",
    "user": {"id": 1, "username": "johndoe", "email": "john@example.com"}
  }
}
```

### Use the token
```http
Authorization: Bearer <access_jwt>
```

### Logout
```http
POST /api/auth/logout
Authorization: Bearer <access_jwt>
Content-Type: application/json

{"refresh": "<refresh_jwt>"}
```

### Refresh token
```http
POST /api/auth/token/refresh
Content-Type: application/json

{"refresh": "<refresh_jwt>"}
```

---

## Search Algorithm

The search endpoint implements a **three-tier ranking system**:

| Tier | Condition | Score Range | Rank Reason |
|------|-----------|-------------|-------------|
| **1** | `category` contains query | 0.80 – 1.00 | `Category match` |
| **2** | `tags` contain query (category doesn't match) | 0.55 – 0.70 | `Tag match (<tag>)` |
| **3** | `name` or `description` contains query | 0.15 – 0.30 | `Name match` / `Description match` |

**Within Tier 1:** Products with more query-matching tags score higher (up to 1.00).

**Within Tier 2:** Exact tag match (e.g. tag = "smartphone") scores 0.70;
partial match (e.g. tag = "smartphone-compatible") scores 0.55.

**Tier 1 always precedes Tier 2, which always precedes Tier 3.**

All matching is case-insensitive and supports partial substrings.

---

## API Reference

### Authentication

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/register` | None | Register new user |
| POST | `/api/auth/login` | None | Login, get tokens |
| POST | `/api/auth/logout` | Bearer | Logout, blacklist token |
| POST | `/api/auth/token/refresh` | None | Refresh access token |

### Products

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/products/` | Bearer | List all products (paginated) |
| GET | `/api/products/{id}/` | Bearer | Get product by ID |
| POST | `/api/products/` | Admin | Create product |
| PUT | `/api/products/{id}/` | Admin | Update product |
| PATCH | `/api/products/{id}/` | Admin | Partial update |
| DELETE | `/api/products/{id}/` | Admin | Delete product |
| GET | `/api/products/search/?q=<query>` | Bearer | Relevance-ranked search |
| GET | `/api/products/category/<name>/` | Bearer | Products by category |

### Search parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `q` | string | **required** | Search query |
| `limit` | int | 20 | Results per page (max 100) |
| `page` | int | 1 | Page number |
| `category_filter` | string | — | Restrict to category |

### List parameters

| Parameter | Description |
|-----------|-------------|
| `category` | Filter by category (case-insensitive) |
| `name` | Filter by name (partial match) |
| `tags` | Filter by tag content (partial match) |
| `ordering` | Order by field (`id`, `product_name`, `category`, `created_at`), prefix `-` for descending |

---

## Running Tests

```bash
# Run full test suite with coverage
pytest

# Run only search tests
pytest tests/test_search.py -v

# Run without coverage (faster)
pytest --no-cov

# Generate HTML coverage report
pytest --cov-report=html
open htmlcov/index.html
```

Coverage target: **≥ 90%** on `authentication` and `products` modules.

---

## Project Structure

```
rivyou/
├── config/                     # Django project configuration
│   ├── __init__.py
│   ├── settings.py             # All settings, reads from .env
│   ├── urls.py                 # Root URL dispatcher
│   ├── exceptions.py           # Custom error response format
│   └── wsgi.py
│
├── authentication/             # JWT auth: register, login, logout
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   └── apps.py
│
├── products/                   # Core product domain
│   ├── models.py               # Product model + tags_list property
│   ├── serializers.py          # Read / write / search serializers
│   ├── views.py                # ModelViewSet + search + by_category
│   ├── search.py               # ← Three-tier ranking engine
│   ├── filters.py              # django-filter FilterSet
│   ├── urls.py
│   ├── apps.py
│   ├── migrations/
│   │   └── 0001_initial.py
│   └── management/
│       └── commands/
│           └── import_products.py
│
├── tests/
│   ├── conftest.py             # Shared fixtures
│   ├── test_authentication.py  # Auth endpoint tests
│   ├── test_search.py          # Search unit + integration tests
│   ├── test_products_crud.py   # CRUD endpoint tests
│   ├── test_import_command.py  # Management command tests
│   └── test_models.py          # Model unit tests
│
├── products_data.csv           # ← Place here (not committed)
├── manage.py
├── requirements.txt
├── pytest.ini
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## Deployment

### Production checklist

```bash
# 1. Set secure environment variables
SECRET_KEY=<long-random-string>
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# 2. Collect static files
python manage.py collectstatic --noinput

# 3. Use Gunicorn instead of the dev server
pip install gunicorn
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4

# 4. Run behind Nginx (handles HTTPS, static files)
```

### Docker production hints

```yaml
# In docker-compose.yml, replace the command with:
command: >
  sh -c "python manage.py migrate --noinput &&
         gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4"
```

---

## Error Response Format

All errors follow a consistent JSON envelope:

```json
{
  "success": false,
  "error": {
    "code": "not_found",
    "message": "The requested resource was not found.",
    "details": {}
  }
}
```

| HTTP Code | `code` | When |
|-----------|--------|------|
| 400 | `bad_request` | Validation failure |
| 401 | `unauthorized` | Missing / invalid JWT |
| 403 | `forbidden` | Insufficient permissions |
| 404 | `not_found` | Resource doesn't exist |
| 500 | `internal_server_error` | Unexpected server error |
