"""Unit tests for Haversine distance, product normalization, and stock freshness."""

from datetime import datetime, timedelta

from app.geo import haversine_km, normalize_product_name, stock_freshness


def test_normalize_product_name():
    assert normalize_product_name("  USB-C 100W GaN Charger! ") == "usbc 100w gan charger"
    assert normalize_product_name("Sony WH-CH520") == normalize_product_name("sony whch520")


def test_haversine_km():
    assert haversine_km(28.5450, 77.1926, 28.5450, 77.1926) == 0.0
    d = haversine_km(28.5450, 77.1926, 28.5550, 77.1926)
    assert 1.05 <= d <= 1.18


def test_stock_freshness_tiers():
    now = datetime(2026, 12, 25, 12, 0, 0)
    assert stock_freshness(now - timedelta(minutes=20), now)[0] == "FRESH"
    assert stock_freshness(now - timedelta(minutes=110), now)[0] == "FRESH"
    assert stock_freshness(now - timedelta(hours=5), now)[0] == "RECENT"
    assert stock_freshness(now - timedelta(hours=25), now)[0] == "STALE"
    assert "d ago" in stock_freshness(now - timedelta(hours=50), now)[2]
