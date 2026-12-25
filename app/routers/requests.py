"""Shopper product request endpoints (including photo uploads)."""

from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.geo import haversine_km, normalize_product_name, stock_freshness
from app.models import ProductRequest, Shop, ShopOffer, utcnow
from app.schemas import OfferRead, ProductRequestCreate, ProductRequestDetail, ProductRequestRead

router = APIRouter(prefix="/api/requests", tags=["Product Requests"])
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def _serialize_offer(offer: ShopOffer, req: ProductRequest, now) -> OfferRead:
    freshness, mins_ago, human = stock_freshness(offer.last_confirmed_at, now=now)
    dist = round(haversine_km(req.latitude, req.longitude, offer.shop.latitude, offer.shop.longitude), 2)
    return OfferRead(
        id=offer.id,
        request_id=offer.request_id,
        shop_id=offer.shop_id,
        shop_name=offer.shop.name,
        shop_address=offer.shop.address,
        shop_phone=offer.shop.phone,
        shop_latitude=offer.shop.latitude,
        shop_longitude=offer.shop.longitude,
        distance_km=dist,
        price=float(offer.price),
        in_stock=offer.in_stock,
        stock_quantity=offer.stock_quantity,
        note=offer.note,
        response_minutes=round(offer.response_minutes, 1),
        last_confirmed_at=offer.last_confirmed_at,
        freshness=freshness,
        confirmed_minutes_ago=mins_ago,
        confirmed_human=human,
        updated_at=offer.updated_at,
    )


def _serialize_summary(req: ProductRequest, shops: list[Shop], now) -> ProductRequestRead:
    nearby_count = sum(
        1 for s in shops if haversine_km(req.latitude, req.longitude, s.latitude, s.longitude) <= req.radius_km
    )
    in_stock_offers = [o for o in req.offers if o.in_stock]
    lowest = min((float(o.price) for o in in_stock_offers), default=None)

    best_fresh = None
    if in_stock_offers:
        latest = max(o.last_confirmed_at for o in in_stock_offers)
        best_fresh, _, _ = stock_freshness(latest, now=now)

    return ProductRequestRead(
        id=req.id,
        product_name=req.product_name,
        normalized_name=req.normalized_name,
        category=req.category,
        brand=req.brand,
        notes=req.notes,
        photo_url=f"/uploads/{req.photo_filename}" if req.photo_filename else None,
        shopper_name=req.shopper_name,
        area_name=req.area_name,
        latitude=req.latitude,
        longitude=req.longitude,
        radius_km=req.radius_km,
        status=req.status,
        created_at=req.created_at,
        offer_count=len(req.offers),
        in_stock_count=len(in_stock_offers),
        lowest_price=lowest,
        best_freshness=best_fresh,
        nearby_shops_count=nearby_count,
    )


@router.get("", response_model=list[ProductRequestRead])
def list_requests(
    category: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    unmet_only: bool = Query(default=False),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProductRequestRead]:
    stmt = (
        select(ProductRequest)
        .options(joinedload(ProductRequest.offers))
        .order_by(ProductRequest.id.desc())
    )
    if category:
        stmt = stmt.where(ProductRequest.category.ilike(category.strip()))
    if status_filter:
        stmt = stmt.where(ProductRequest.status == status_filter.strip().upper())

    rows = list(db.scalars(stmt).unique().all())
    shops = list(db.scalars(select(Shop)).all())
    now = utcnow()

    result = [_serialize_summary(r, shops, now) for r in rows]
    if unmet_only:
        result = [r for r in result if r.in_stock_count == 0]
    if q:
        needle = q.strip().lower()
        result = [
            r for r in result
            if needle in r.product_name.lower() or needle in r.brand.lower() or needle in r.area_name.lower()
        ]
    return result


@router.get("/{request_id}", response_model=ProductRequestDetail)
def get_request_detail(
    request_id: int,
    sort_by: str = Query(default="price", pattern="^(price|distance|freshness)$"),
    db: Session = Depends(get_db),
) -> ProductRequestDetail:
    stmt = (
        select(ProductRequest)
        .options(joinedload(ProductRequest.offers).joinedload(ShopOffer.shop))
        .where(ProductRequest.id == request_id)
    )
    req = db.scalars(stmt).unique().first()
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Request {request_id} not found.")

    shops = list(db.scalars(select(Shop).order_by(Shop.id)).all())
    now = utcnow()
    summary = _serialize_summary(req, shops, now)

    offers_out = [_serialize_offer(o, req, now) for o in req.offers]
    if sort_by == "price":
        offers_out.sort(key=lambda o: (not o.in_stock, o.price, o.distance_km))
    elif sort_by == "distance":
        offers_out.sort(key=lambda o: (not o.in_stock, o.distance_km, o.price))
    else:
        offers_out.sort(key=lambda o: (not o.in_stock, o.confirmed_minutes_ago, o.price))

    nearby = []
    for s in shops:
        dist = round(haversine_km(req.latitude, req.longitude, s.latitude, s.longitude), 2)
        if dist <= req.radius_km:
            nearby.append(
                {
                    "id": s.id,
                    "name": s.name,
                    "category": s.category,
                    "address": s.address,
                    "phone": s.phone,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "distance_km": dist,
                }
            )
    nearby.sort(key=lambda s: s["distance_km"])

    return ProductRequestDetail(**summary.model_dump(), offers=offers_out, nearby_shops=nearby)


@router.post("", response_model=ProductRequestRead, status_code=status.HTTP_201_CREATED)
def create_request(payload: ProductRequestCreate, db: Session = Depends(get_db)) -> ProductRequestRead:
    req = ProductRequest(
        product_name=payload.product_name.strip(),
        normalized_name=normalize_product_name(payload.product_name),
        category=payload.category.strip(),
        brand=payload.brand.strip(),
        notes=payload.notes.strip(),
        shopper_name=payload.shopper_name.strip(),
        area_name=payload.area_name.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        radius_km=payload.radius_km,
        status="OPEN",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    shops = list(db.scalars(select(Shop)).all())
    return _serialize_summary(req, shops, utcnow())


@router.post("/{request_id}/photo")
async def upload_request_photo(
    request_id: int,
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    req = db.get(ProductRequest, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Request {request_id} not found.")

    ext = Path(photo.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: jpg, jpeg, png, webp.",
        )

    raw = await photo.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Photo is too large (max 5 MB).",
        )

    upload_dir = Path(settings.upload_folder)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"req_{req.id}_{uuid.uuid4().hex[:10]}{ext}"
    (upload_dir / filename).write_bytes(raw)

    if req.photo_filename:
        old = upload_dir / req.photo_filename
        if old.exists():
            old.unlink(missing_ok=True)

    req.photo_filename = filename
    db.commit()
    return {"request_id": req.id, "photo_url": f"/uploads/{filename}"}
