"""Store offer submission and stock re-confirmation endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ProductRequest, Shop, ShopOffer, utcnow
from app.routers.requests import _serialize_offer
from app.schemas import OfferRead, OfferUpsert
from app.security import verify_key

router = APIRouter(prefix="/api", tags=["Shop Offers"])


def _verify_shop_header(shop: Shop, x_shop_key: str | None) -> None:
    if not x_shop_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Shop-Key header.",
        )
    if not verify_key(x_shop_key.strip(), shop.api_key_hash):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid X-Shop-Key for this shop.",
        )


@router.post("/requests/{request_id}/offers", response_model=OfferRead, status_code=status.HTTP_201_CREATED)
def upsert_shop_offer(
    request_id: int,
    payload: OfferUpsert,
    x_shop_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> OfferRead:
    """Post a new price/availability offer or update an existing offer for the same shop."""
    req = db.get(ProductRequest, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Request {request_id} not found.")

    shop = db.get(Shop, payload.shop_id)
    if shop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Shop {payload.shop_id} not found.")
    _verify_shop_header(shop, x_shop_key)

    now = utcnow()
    existing = db.scalar(
        select(ShopOffer).where(ShopOffer.request_id == request_id, ShopOffer.shop_id == payload.shop_id)
    )

    if existing is not None:
        existing.price = payload.price
        existing.in_stock = payload.in_stock
        existing.stock_quantity = payload.stock_quantity if payload.in_stock else 0
        existing.note = payload.note.strip()
        existing.last_confirmed_at = now
        existing.updated_at = now
        offer = existing
    else:
        resp_mins = max(0.0, round((now - req.created_at).total_seconds() / 60.0, 1))
        offer = ShopOffer(
            request_id=request_id,
            shop_id=payload.shop_id,
            price=payload.price,
            in_stock=payload.in_stock,
            stock_quantity=payload.stock_quantity if payload.in_stock else 0,
            note=payload.note.strip(),
            response_minutes=resp_mins,
            last_confirmed_at=now,
        )
        db.add(offer)

    if payload.in_stock and req.status == "OPEN":
        req.status = "ANSWERED"

    db.commit()
    loaded = db.scalar(
        select(ShopOffer).options(joinedload(ShopOffer.shop)).where(ShopOffer.id == offer.id)
    )
    assert loaded is not None
    return _serialize_offer(loaded, req, now)


@router.post("/offers/{offer_id}/confirm-stock", response_model=OfferRead)
def confirm_stock(
    offer_id: int,
    x_shop_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> OfferRead:
    """Refresh last_confirmed_at so shoppers know the item is still in stock right now."""
    offer = db.scalar(
        select(ShopOffer)
        .options(joinedload(ShopOffer.shop), joinedload(ShopOffer.product_request))
        .where(ShopOffer.id == offer_id)
    )
    if offer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Offer {offer_id} not found.")
    _verify_shop_header(offer.shop, x_shop_key)

    now = utcnow()
    offer.last_confirmed_at = now
    offer.updated_at = now
    db.commit()
    return _serialize_offer(offer, offer.product_request, now)
