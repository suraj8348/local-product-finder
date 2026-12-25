# Power BI Setup Guide — Local Product Finder

This folder gives you two easy ways to build the Power BI dashboard for **Local Product Finder**.

## Option 1: Load Live CSV Feeds (Fastest)
1. Start the FastAPI server (`.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001`).
2. Open **Power BI Desktop** → **Get Data** → **Web** (or download and pick **Text/CSV**):
   - `http://127.0.0.1:8001/api/analytics/export/requests.csv`
   - `http://127.0.0.1:8001/api/analytics/export/offers.csv`
   - `http://127.0.0.1:8001/api/analytics/export/response-times.csv`
   - `http://127.0.0.1:8001/api/analytics/export/unmet-demand.csv`
   *(Offline sample CSVs exported from the demo dataset are also saved in `powerbi/data/`.)*

## Option 2: Connect Directly to MySQL 8.0 Views
1. Start `docker compose up --build` and run `sql/analytics_queries.sql` against `product_finder_db`.
2. In Power BI Desktop → **Get Data** → **MySQL database** → Server: `127.0.0.1:3306`, Database: `product_finder_db`.
3. Select the 4 pre-built views:
   - `vw_shop_response_times`
   - `vw_unmet_demand`
   - `vw_price_spread`
   - `vw_daily_demand_trends`

## Suggested Relationships
- `product_requests[id]` (1) → (*) `shop_offers[request_id]`
- `shop_response_times[shop_id]` (1) → (*) `shop_offers[shop_id]`

## Useful DAX Measures
```dax
Total Requests = COUNTROWS(product_requests)

Answered Requests =
CALCULATE(
    DISTINCTCOUNT(shop_offers[request_id]),
    shop_offers[in_stock] = TRUE()
)

Answer Rate % =
DIVIDE([Answered Requests], [Total Requests], 0)

Avg Response Time (min) =
AVERAGE(shop_offers[response_minutes])

Fresh Offers % =
DIVIDE(
    CALCULATE(COUNTROWS(shop_offers), shop_offers[freshness] = "FRESH"),
    COUNTROWS(shop_offers),
    0
)

Unmet Request Total =
SUM(unmet_demand[request_count])
```

## Recommended Dashboard Pages
1. **Overview & KPIs:** Cards (`Total Requests`, `Answer Rate %`, `Avg Response Time`, `Unmet Request Total`) + daily request vs. answered line chart.
2. **Store Response Times:** Horizontal bar chart (`shop_name` vs `avg_response_minutes`), table showing `in_stock_rate_pct` and `fresh_confirmation_pct`.
3. **Unmet Demand Gaps:** Bar chart (`product_name` vs `request_count` from `unmet_demand`), slicer by `category` and `areas` — highlights products local shops should start stocking!
