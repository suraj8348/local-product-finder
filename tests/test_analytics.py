"""Tests for response-time analytics, unmet-demand detection, and Power BI CSV exports."""

from app.seed import seed_demo_data


def test_analytics_and_powerbi_csv_exports(client, session_factory):
    with session_factory() as db:
        assert seed_demo_data(db) is True
        assert seed_demo_data(db) is False

    summary = client.get("/api/analytics/summary").json()
    assert summary["total_shops"] == 5
    assert summary["total_requests"] == 12
    assert summary["answered_requests"] == 3
    assert summary["unmet_product_groups"] == 3
    assert summary["avg_response_minutes"] > 0

    # Response times sorted fastest first
    rt = client.get("/api/analytics/response-times").json()
    assert rt[0]["shop_name"] == "CarePlus Pharmacy"
    assert rt[0]["avg_response_minutes"] == 11.0

    # Unmet demand puts the 4-request USB-C charger at the top despite 1 out-of-stock reply
    unmet = client.get("/api/analytics/unmet-demand").json()
    assert unmet[0]["product_name"] == "USB-C 100W GaN Charger"
    assert unmet[0]["request_count"] == 4
    assert unmet[0]["out_of_stock_replies"] == 1
    assert unmet[1]["product_name"] == "Raspberry Pi 5 8GB"
    assert unmet[1]["request_count"] == 3

    # All 4 Power BI CSV feeds return valid text/csv
    for path in (
        "/api/analytics/export/requests.csv",
        "/api/analytics/export/offers.csv",
        "/api/analytics/export/response-times.csv",
        "/api/analytics/export/unmet-demand.csv",
    ):
        res = client.get(path)
        assert res.status_code == 200
        assert "text/csv" in res.headers["content-type"]
        assert len(res.text.splitlines()) >= 4

    # Health and HTML UI check
    assert client.get("/api/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/favicon.ico").status_code == 204
