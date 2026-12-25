"""Analytics endpoints and Power BI-ready CSV exports."""

from collections import defaultdict
import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.geo import stock_freshness
from app.models import ProductRequest, Shop, ShopOffer, utcnow

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Power BI"])


def _safe_csv(val) -> str:
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _csv_response(filename: str, headers: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_safe_csv(v) for v in row])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def compute_response_times(db: Session) -> list[dict]:
    shops = list(db.scalars(select(Shop).options(joinedload(Shop.offers)).order_by(Shop.id)).unique().all())
    now = utcnow()
    rows = []
    for s in shops:
        offers = s.offers
        if not offers:
            rows.append(
                {
                    "shop_id": s.id,
                    "shop_name": s.name,
                    "shop_category": s.category,
                    "total_offers": 0,
                    "avg_response_minutes": None,
                    "fastest_response_minutes": None,
                    "slowest_response_minutes": None,
                    "in_stock_offers": 0,
                    "in_stock_rate_pct": 0.0,
                    "fresh_confirmation_pct": 0.0,
                }
            )
            continue

        times = [float(o.response_minutes) for o in offers]
        in_stock = sum(1 for o in offers if o.in_stock)
        fresh = sum(1 for o in offers if stock_freshness(o.last_confirmed_at, now=now)[0] == "FRESH")
        rows.append(
            {
                "shop_id": s.id,
                "shop_name": s.name,
                "shop_category": s.category,
                "total_offers": len(offers),
                "avg_response_minutes": round(sum(times) / len(times), 1),
                "fastest_response_minutes": round(min(times), 1),
                "slowest_response_minutes": round(max(times), 1),
                "in_stock_offers": in_stock,
                "in_stock_rate_pct": round(100.0 * in_stock / len(offers), 1),
                "fresh_confirmation_pct": round(100.0 * fresh / len(offers), 1),
            }
        )

    rows.sort(key=lambda r: (r["avg_response_minutes"] is None, r["avg_response_minutes"] or 0))
    return rows


def compute_unmet_demand(db: Session) -> list[dict]:
    """Identify frequently requested products that have ZERO local in-stock offers."""
    requests = list(
        db.scalars(select(ProductRequest).options(joinedload(ProductRequest.offers))).unique().all()
    )
    groups: dict[tuple[str, str], dict] = defaultdict(
        lambda: {
            "sample_product_name": "",
            "request_count": 0,
            "areas": set(),
            "out_of_stock_replies": 0,
            "latest_requested_at": None,
        }
    )

    # First mark which normalized product names have at least one in-stock offer
    has_stock: set[tuple[str, str]] = set()
    for r in requests:
        if any(o.in_stock for o in r.offers):
            has_stock.add((r.normalized_name, r.category))

    for r in requests:
        key = (r.normalized_name, r.category)
        if key in has_stock:
            continue
        g = groups[key]
        if not g["sample_product_name"]:
            g["sample_product_name"] = r.product_name
        g["request_count"] += 1
        g["areas"].add(r.area_name)
        g["out_of_stock_replies"] += sum(1 for o in r.offers if not o.in_stock)
        if g["latest_requested_at"] is None or r.created_at > g["latest_requested_at"]:
            g["latest_requested_at"] = r.created_at

    out = [
        {
            "normalized_name": norm,
            "product_name": data["sample_product_name"],
            "category": cat,
            "request_count": data["request_count"],
            "area_spread": len(data["areas"]),
            "areas": ", ".join(sorted(data["areas"])),
            "out_of_stock_replies": data["out_of_stock_replies"],
            "latest_requested_at": data["latest_requested_at"].isoformat(),
        }
        for (norm, cat), data in groups.items()
    ]
    out.sort(key=lambda x: (-x["request_count"], -x["area_spread"], x["product_name"]))
    return out


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)) -> dict:
    requests = list(
        db.scalars(select(ProductRequest).options(joinedload(ProductRequest.offers))).unique().all()
    )
    shops = list(db.scalars(select(Shop)).all())
    offers = list(db.scalars(select(ShopOffer)).all())
    now = utcnow()

    answered = sum(1 for r in requests if any(o.in_stock for o in r.offers))
    fresh_offers = sum(
        1 for o in offers if o.in_stock and stock_freshness(o.last_confirmed_at, now=now)[0] == "FRESH"
    )
    avg_resp = round(sum(float(o.response_minutes) for o in offers) / len(offers), 1) if offers else 0.0
    unmet = compute_unmet_demand(db)

    return {
        "total_requests": len(requests),
        "total_shops": len(shops),
        "answered_requests": answered,
        "answered_rate_pct": round(100.0 * answered / len(requests), 1) if requests else 0.0,
        "avg_response_minutes": avg_resp,
        "fresh_in_stock_offers": fresh_offers,
        "unmet_product_groups": len(unmet),
        "unmet_request_count": sum(u["request_count"] for u in unmet),
    }


@router.get("/response-times")
def get_response_times(db: Session = Depends(get_db)) -> list[dict]:
    return compute_response_times(db)


@router.get("/unmet-demand")
def get_unmet_demand(db: Session = Depends(get_db)) -> list[dict]:
    return compute_unmet_demand(db)


@router.get("/export/requests.csv")
def export_requests_csv(db: Session = Depends(get_db)) -> Response:
    rows = db.scalars(select(ProductRequest).order_by(ProductRequest.id)).all()
    return _csv_response(
        "product_requests.csv",
        ["id", "product_name", "normalized_name", "category", "brand", "area_name", "latitude", "longitude", "status", "created_at"],
        [
            [r.id, r.product_name, r.normalized_name, r.category, r.brand, r.area_name, r.latitude, r.longitude, r.status, r.created_at.isoformat()]
            for r in rows
        ],
    )


@router.get("/export/offers.csv")
def export_offers_csv(db: Session = Depends(get_db)) -> Response:
    now = utcnow()
    rows = db.scalars(
        select(ShopOffer).options(joinedload(ShopOffer.shop), joinedload(ShopOffer.product_request)).order_by(ShopOffer.id)
    ).all()
    return _csv_response(
        "shop_offers.csv",
        ["offer_id", "request_id", "product_name", "shop_id", "shop_name", "price", "in_stock", "stock_quantity", "response_minutes", "freshness", "last_confirmed_at"],
        [
            [
                o.id, o.request_id, o.product_request.product_name, o.shop_id, o.shop.name,
                float(o.price), o.in_stock, o.stock_quantity, round(o.response_minutes, 1),
                stock_freshness(o.last_confirmed_at, now=now)[0], o.last_confirmed_at.isoformat(),
            ]
            for o in rows
        ],
    )


@router.get("/export/response-times.csv")
def export_response_times_csv(db: Session = Depends(get_db)) -> Response:
    data = compute_response_times(db)
    return _csv_response(
        "shop_response_times.csv",
        ["shop_id", "shop_name", "shop_category", "total_offers", "avg_response_minutes", "fastest_response_minutes", "slowest_response_minutes", "in_stock_offers", "in_stock_rate_pct", "fresh_confirmation_pct"],
        [
            [
                r["shop_id"], r["shop_name"], r["shop_category"], r["total_offers"],
                r["avg_response_minutes"], r["fastest_response_minutes"], r["slowest_response_minutes"],
                r["in_stock_offers"], r["in_stock_rate_pct"], r["fresh_confirmation_pct"],
            ]
            for r in data
        ],
    )


@router.get("/export/unmet-demand.csv")
def export_unmet_demand_csv(db: Session = Depends(get_db)) -> Response:
    data = compute_unmet_demand(db)
    return _csv_response(
        "unmet_demand.csv",
        ["normalized_name", "product_name", "category", "request_count", "area_spread", "areas", "out_of_stock_replies", "latest_requested_at"],
        [
            [
                r["normalized_name"], r["product_name"], r["category"], r["request_count"],
                r["area_spread"], r["areas"], r["out_of_stock_replies"], r["latest_requested_at"],
            ]
            for r in data
        ],
    )
