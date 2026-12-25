# Local Product Finder

A backend and analytics project built with **Python, FastAPI, MySQL, SQL, and Power BI** that lets shoppers share a product photo, request prices and stock availability from nearby stores, see when stock was last confirmed before travelling, and analyze store response times and unmet demand gaps in Power BI.

## Screenshots

### Price & Stock Freshness Comparison (FRESH / RECENT / STALE)
![Local Product Finder Dashboard](docs/screenshots/dashboard.png)

### Analytics & Power BI CSV Data Feeds
![Local Product Finder Analytics](docs/screenshots/analytics.png)

## What It Does

1. **Shopper Requests with Photos (`app/routers/requests.py`):**
   - Shoppers post a product name, category, brand, area/coordinates, search radius (`km`), and an optional photo (`jpg`, `png`, `webp`, max 5 MB, saved under `uploads/` with UUID filenames).
   - Nearby shops are matched automatically using the **Haversine** formula.
2. **Price & Stock Freshness Comparison (`app/routers/offers.py`, `app/geo.py`):**
   - Shops post or update offers using their `X-Shop-Key` (demo shops use `demo-shop-key`).
   - Every offer shows **`last_confirmed_at`** as a clear freshness label:
     - **`FRESH`** (`<= 2h` ago)
     - **`RECENT`** (`<= 12h` ago)
     - **`STALE`** (`> 12h` ago — call before visiting)
   - Shops can click **Confirm Still In Stock** (`POST /api/offers/{id}/confirm-stock`) to refresh the confirmation timestamp live.
   - Shoppers can sort offers by **Lowest Price**, **Nearest Store**, or **Most Recently Confirmed**.
3. **SQL Views & Power BI Analytics (`sql/analytics_queries.sql`, `powerbi/POWER_BI_GUIDE.md`):**
   - Tracks average/fastest/slowest **`response_minutes`** per store and `fresh_confirmation_pct`.
   - Identifies **frequently requested products with zero local in-stock offers** (`vw_unmet_demand`), even when a shop replied "out of stock".
   - Exports 4 clean CSV feeds (formula-injection safe) ready to import directly into **Power BI Desktop** — plus offline sample CSV snapshots in `powerbi/data/`.

## Folder Structure

```text
local-product-finder/
├── app/
│   ├── main.py                # FastAPI app, lifespan, static/upload mounts
│   ├── config.py              # Settings from env / .env
│   ├── database.py            # SQLAlchemy engine (MySQL & SQLite)
│   ├── models.py              # Shop, ProductRequest, ShopOffer
│   ├── schemas.py             # Pydantic models
│   ├── geo.py                 # Haversine distance, normalization, freshness tiers
│   ├── security.py            # PBKDF2-SHA256 shop API key hashing
│   ├── seed.py                # Demo data (5 shops, 12 requests, 3 unmet gaps)
│   ├── routers/               # shops, requests, offers, analytics
│   └── static/                # Clean light HTML/CSS/JS UI + mini-map + bar charts
├── sql/
│   ├── schema.sql             # MySQL 8.0 InnoDB tables
│   └── analytics_queries.sql  # 4 SQL views for Power BI
├── powerbi/
│   ├── POWER_BI_GUIDE.md      # Power BI connection, DAX measures, dashboard pages
│   └── data/                  # Sample exported CSVs for quick testing
├── tests/                     # pytest suite (geo, offers/auth, analytics/CSVs)
├── postman/                   # Postman collection
├── .github/workflows/ci.yml   # pytest on SQLite & MySQL 8.0
├── Dockerfile
├── docker-compose.yml         # FastAPI + MySQL 8.0
└── requirements.txt
```

## How to Run

### Local (SQLite, no extra setup — runs on port 8001)

```powershell
cd c:\Users\HP\Desktop\EXITTT\local-product-finder
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

Open:
- **Web UI:** http://127.0.0.1:8001/
- **Swagger Docs:** http://127.0.0.1:8001/docs

*(Port `8001` avoids conflicting with CycleSwap on `8000` and Lost & Found on `5000`!)*

- Demo shop key (`X-Shop-Key`): **`demo-shop-key`**

### With Docker + MySQL 8.0

```bash
docker compose up --build
```

MySQL starts on port `3306` with both `sql/schema.sql` and the 4 analytical views in `sql/analytics_queries.sql`.

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

Against MySQL 8.0:

```powershell
$env:TEST_DATABASE_URL="mysql+pymysql://pf_user:pf_password@127.0.0.1:3306/product_finder_db"
.\.venv\Scripts\python.exe -m pytest -v
```

## Main API Endpoints

| Method | Endpoint | What it does |
|--------|----------|--------------|
| `GET` | `/api/health` | Health & DB check |
| `GET` / `POST` | `/api/shops` | List nearby shops or register a shop (returns `X-Shop-Key`) |
| `GET` / `POST` | `/api/requests` | List/filter requests (`?unmet_only=true`) or post a request |
| `GET` | `/api/requests/{id}?sort_by=price` | Detail view with offers (`price`, `distance`, `freshness`) |
| `POST` | `/api/requests/{id}/photo` | Upload optional product photo (`jpg/png/webp`, max 5 MB) |
| `POST` | `/api/requests/{id}/offers` | Post/update a shop offer (requires `X-Shop-Key`) |
| `POST` | `/api/offers/{id}/confirm-stock` | Refresh `last_confirmed_at` (requires `X-Shop-Key`) |
| `GET` | `/api/analytics/summary` | KPI counts & avg response time |
| `GET` | `/api/analytics/response-times` | Store response-time leaderboard |
| `GET` | `/api/analytics/unmet-demand` | Frequently requested products with zero local stock |
| `GET` | `/api/analytics/export/*.csv` | 4 Power BI-ready CSV exports |
