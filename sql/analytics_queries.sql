-- Analytical SQL Views & Queries for Power BI (MySQL 8.0)
-- Connect Power BI Desktop directly to these views OR use the /api/analytics/export/*.csv feeds.

USE product_finder_db;

-- 1. Store response time leaderboard & freshness rate
CREATE OR REPLACE VIEW vw_shop_response_times AS
SELECT
    s.id AS shop_id,
    s.name AS shop_name,
    s.category AS shop_category,
    COUNT(o.id) AS total_offers,
    ROUND(AVG(o.response_minutes), 1) AS avg_response_minutes,
    ROUND(MIN(o.response_minutes), 1) AS fastest_response_minutes,
    ROUND(MAX(o.response_minutes), 1) AS slowest_response_minutes,
    SUM(CASE WHEN o.in_stock = TRUE THEN 1 ELSE 0 END) AS in_stock_offers,
    ROUND(
        100.0 * SUM(CASE WHEN o.in_stock = TRUE THEN 1 ELSE 0 END) / NULLIF(COUNT(o.id), 0),
        1
    ) AS in_stock_rate_pct,
    ROUND(
        100.0 * SUM(CASE WHEN TIMESTAMPDIFF(MINUTE, o.last_confirmed_at, UTC_TIMESTAMP()) <= 120 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(o.id), 0),
        1
    ) AS fresh_confirmation_pct
FROM shops s
LEFT JOIN shop_offers o ON o.shop_id = s.id
GROUP BY s.id, s.name, s.category
ORDER BY avg_response_minutes ASC;

-- 2. Frequently requested products with ZERO local in-stock offers (unmet demand)
CREATE OR REPLACE VIEW vw_unmet_demand AS
SELECT
    r.normalized_name,
    MIN(r.product_name) AS sample_product_name,
    r.category,
    COUNT(DISTINCT r.id) AS request_count,
    COUNT(DISTINCT r.area_name) AS area_spread,
    GROUP_CONCAT(DISTINCT r.area_name ORDER BY r.area_name SEPARATOR ', ') AS areas,
    MAX(r.created_at) AS latest_requested_at
FROM product_requests r
LEFT JOIN shop_offers o
    ON o.request_id = r.id AND o.in_stock = TRUE
GROUP BY r.normalized_name, r.category
HAVING COUNT(o.id) = 0
ORDER BY request_count DESC, latest_requested_at DESC;

-- 3. Price spread comparison for answered product requests
CREATE OR REPLACE VIEW vw_price_spread AS
SELECT
    r.id AS request_id,
    r.product_name,
    r.category,
    COUNT(o.id) AS in_stock_offers,
    ROUND(MIN(o.price), 2) AS min_price,
    ROUND(AVG(o.price), 2) AS avg_price,
    ROUND(MAX(o.price), 2) AS max_price,
    ROUND(MAX(o.price) - MIN(o.price), 2) AS potential_savings
FROM product_requests r
JOIN shop_offers o ON o.request_id = r.id AND o.in_stock = TRUE
GROUP BY r.id, r.product_name, r.category
ORDER BY potential_savings DESC;

-- 4. Daily request vs answered trend
CREATE OR REPLACE VIEW vw_daily_demand_trends AS
SELECT
    DATE(r.created_at) AS request_date,
    COUNT(DISTINCT r.id) AS total_requests,
    COUNT(DISTINCT CASE WHEN o.in_stock = TRUE THEN r.id END) AS requests_with_stock,
    ROUND(AVG(o.response_minutes), 1) AS avg_response_minutes
FROM product_requests r
LEFT JOIN shop_offers o ON o.request_id = r.id
GROUP BY DATE(r.created_at)
ORDER BY request_date ASC;
