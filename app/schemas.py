"""Pydantic schemas for Local Product Finder."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ShopCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    address: str = Field(..., min_length=3, max_length=200)
    phone: str = Field(default="", max_length=40)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class ShopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    address: str
    phone: str
    latitude: float
    longitude: float
    created_at: datetime


class ProductRequestCreate(BaseModel):
    product_name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    brand: str = Field(default="", max_length=60)
    notes: str = Field(default="", max_length=1000)
    shopper_name: str = Field(..., min_length=1, max_length=80)
    area_name: str = Field(default="Central Area", max_length=100)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    radius_km: float = Field(default=5.0, gt=0, le=50)


class OfferUpsert(BaseModel):
    shop_id: int = Field(..., gt=0)
    price: Decimal = Field(..., ge=0)
    in_stock: bool = True
    stock_quantity: int = Field(default=1, ge=0)
    note: str = Field(default="", max_length=255)


class OfferRead(BaseModel):
    id: int
    request_id: int
    shop_id: int
    shop_name: str
    shop_address: str
    shop_phone: str
    shop_latitude: float
    shop_longitude: float
    distance_km: float
    price: float
    in_stock: bool
    stock_quantity: int
    note: str
    response_minutes: float
    last_confirmed_at: datetime
    freshness: str
    confirmed_minutes_ago: int
    confirmed_human: str
    updated_at: datetime


class ProductRequestRead(BaseModel):
    id: int
    product_name: str
    normalized_name: str
    category: str
    brand: str
    notes: str
    photo_url: str | None = None
    shopper_name: str
    area_name: str
    latitude: float
    longitude: float
    radius_km: float
    status: str
    created_at: datetime
    offer_count: int = 0
    in_stock_count: int = 0
    lowest_price: float | None = None
    best_freshness: str | None = None
    nearby_shops_count: int = 0


class ProductRequestDetail(ProductRequestRead):
    offers: list[OfferRead] = Field(default_factory=list)
    nearby_shops: list[dict] = Field(default_factory=list)
