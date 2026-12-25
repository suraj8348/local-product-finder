"""Shop directory and registration endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Shop
from app.schemas import ShopCreate, ShopRead
from app.security import generate_shop_key, hash_key

router = APIRouter(prefix="/api/shops", tags=["Shops"])


@router.get("", response_model=list[ShopRead])
def list_shops(db: Session = Depends(get_db)) -> list[Shop]:
    return list(db.scalars(select(Shop).order_by(Shop.id)).all())


@router.post("", status_code=status.HTTP_201_CREATED)
def register_shop(payload: ShopCreate, db: Session = Depends(get_db)) -> dict:
    api_key = generate_shop_key()
    shop = Shop(
        name=payload.name.strip(),
        category=payload.category.strip(),
        address=payload.address.strip(),
        phone=payload.phone.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        api_key_hash=hash_key(api_key),
    )
    db.add(shop)
    db.commit()
    db.refresh(shop)
    return {
        "shop": ShopRead.model_validate(shop).model_dump(mode="json"),
        "shop_api_key": api_key,
        "note": "Save this X-Shop-Key — you need it to post offers and confirm stock.",
    }
