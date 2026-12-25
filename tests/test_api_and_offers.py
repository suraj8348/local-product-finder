"""Integration tests for requests, photo upload, shop auth, offers, and stock confirmation."""

from datetime import timedelta

from app.models import ShopOffer, utcnow


def test_request_photo_offer_upsert_and_confirm_stock(client, session_factory):
    # Register shop and get its X-Shop-Key
    shop_res = client.post(
        "/api/shops",
        json={
            "name": "Alpha Electronics",
            "category": "Electronics",
            "address": "10 Main St",
            "phone": "99999-11111",
            "latitude": 28.5455,
            "longitude": 77.1930,
        },
    )
    assert shop_res.status_code == 201
    shop_id = shop_res.json()["shop"]["id"]
    shop_key = shop_res.json()["shop_api_key"]

    # Shopper posts product request
    req = client.post(
        "/api/requests",
        json={
            "product_name": "Mechanical Keyboard",
            "category": "Electronics",
            "brand": "Keychron",
            "shopper_name": "Riya",
            "area_name": "Main Market",
            "latitude": 28.5450,
            "longitude": 77.1926,
            "radius_km": 3.0,
        },
    ).json()
    assert req["nearby_shops_count"] == 1

    # Reject bad photo extension, accept PNG
    bad_pic = client.post(
        f"/api/requests/{req['id']}/photo",
        files={"photo": ("malware.exe", b"bad", "application/octet-stream")},
    )
    assert bad_pic.status_code == 400

    good_pic = client.post(
        f"/api/requests/{req['id']}/photo",
        files={"photo": ("keyboard.png", b"\x89PNG\r\n\x1a\nimg", "image/png")},
    )
    assert good_pic.status_code == 200
    assert good_pic.json()["photo_url"].startswith("/uploads/req_")

    # Offer requires valid X-Shop-Key
    payload = {"shop_id": shop_id, "price": 3200, "in_stock": True, "stock_quantity": 2, "note": "Blue switch"}
    assert client.post(f"/api/requests/{req['id']}/offers", json=payload).status_code == 401
    assert (
        client.post(
            f"/api/requests/{req['id']}/offers", json=payload, headers={"X-Shop-Key": "wrong"}
        ).status_code
        == 403
    )

    created = client.post(
        f"/api/requests/{req['id']}/offers", json=payload, headers={"X-Shop-Key": shop_key}
    )
    assert created.status_code == 201
    offer_id = created.json()["id"]
    assert created.json()["freshness"] == "FRESH"

    # Re-posting from same shop updates the offer instead of duplicating it
    payload["price"] = 2999
    updated = client.post(
        f"/api/requests/{req['id']}/offers", json=payload, headers={"X-Shop-Key": shop_key}
    )
    assert updated.status_code == 201
    assert updated.json()["id"] == offer_id
    assert updated.json()["price"] == 2999.0

    # Simulate stale confirmation, then verify confirm-stock refreshes it to FRESH
    with session_factory() as db:
        offer = db.get(ShopOffer, offer_id)
        offer.last_confirmed_at = utcnow() - timedelta(hours=30)
        db.commit()

    stale_detail = client.get(f"/api/requests/{req['id']}").json()
    assert stale_detail["offers"][0]["freshness"] == "STALE"

    reconfirmed = client.post(
        f"/api/offers/{offer_id}/confirm-stock", headers={"X-Shop-Key": shop_key}
    )
    assert reconfirmed.status_code == 200
    assert reconfirmed.json()["freshness"] == "FRESH"
