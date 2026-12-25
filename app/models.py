"""ORM models for shops, shopper product requests, and store stock/price offers."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


PRODUCT_CATEGORIES = [
    "Electronics",
    "Pharmacy",
    "Hardware",
    "Books & Stationery",
    "Sports",
    "Home & Kitchen",
    "Groceries",
    "Other",
]


class Shop(Base):
    __tablename__ = "shops"
    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_shop_lat"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_shop_lng"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    address: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    offers: Mapped[list["ShopOffer"]] = relationship(back_populates="shop")


class ProductRequest(Base):
    __tablename__ = "product_requests"
    __table_args__ = (
        CheckConstraint("status IN ('OPEN', 'ANSWERED', 'FULFILLED', 'CLOSED')", name="ck_req_status"),
        CheckConstraint("radius_km > 0 AND radius_km <= 50", name="ck_req_radius"),
        Index("ix_requests_status_category", "status", "category"),
        Index("ix_requests_normalized", "normalized_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    brand: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    photo_filename: Mapped[str | None] = mapped_column(String(120), nullable=True)

    shopper_name: Mapped[str] = mapped_column(String(80), nullable=False)
    area_name: Mapped[str] = mapped_column(String(100), default="Central Area", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    radius_km: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)

    status: Mapped[str] = mapped_column(String(20), default="OPEN", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    offers: Mapped[list["ShopOffer"]] = relationship(
        back_populates="product_request", cascade="all, delete-orphan"
    )


class ShopOffer(Base):
    __tablename__ = "shop_offers"
    __table_args__ = (
        UniqueConstraint("request_id", "shop_id", name="uq_offer_request_shop"),
        CheckConstraint("price >= 0", name="ck_offer_price_non_neg"),
        CheckConstraint("stock_quantity >= 0", name="ck_offer_stock_non_neg"),
        Index("ix_offers_confirmed", "last_confirmed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("product_requests.id", ondelete="CASCADE"), nullable=False
    )
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    note: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    # Minutes between the shopper request and this shop's first reply (used in Power BI)
    response_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    # Updated whenever the shop explicitly confirms stock is still available
    last_confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    product_request: Mapped["ProductRequest"] = relationship(back_populates="offers")
    shop: Mapped["Shop"] = relationship(back_populates="offers")
