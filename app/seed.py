"""Demo dataset showcasing store response speeds, stock freshness, and unmet demand."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.geo import normalize_product_name
from app.models import ProductRequest, Shop, ShopOffer, utcnow
from app.security import hash_key

# Demo shops share this key so evaluators can post/confirm offers easily
DEMO_SHOP_KEY = "demo-shop-key"


def seed_demo_data(db: Session) -> bool:
    if db.scalar(select(Shop.id).limit(1)) is not None:
        return False

    now = utcnow()
    key_hash = hash_key(DEMO_SHOP_KEY)

    shops = [
        Shop(
            name="VoltTech Electronics",
            category="Electronics",
            address="12 Market Road, Sector 18",
            phone="+91-98100-11001",
            latitude=28.5455,
            longitude=77.1932,
            api_key_hash=key_hash,
        ),
        Shop(
            name="CityCore Gadgets",
            category="Electronics",
            address="44 Metro Plaza, Gate 2",
            phone="+91-98100-11002",
            latitude=28.5518,
            longitude=77.1990,
            api_key_hash=key_hash,
        ),
        Shop(
            name="QuickMart Electronics",
            category="Electronics",
            address="8 Ring Road Arcade",
            phone="+91-98100-11003",
            latitude=28.5415,
            longitude=77.1865,
            api_key_hash=key_hash,
        ),
        Shop(
            name="CarePlus Pharmacy",
            category="Pharmacy",
            address="3 Library Cross Street",
            phone="+91-98100-11004",
            latitude=28.5468,
            longitude=77.1910,
            api_key_hash=key_hash,
        ),
        Shop(
            name="Metro Sports Hub",
            category="Sports",
            address="21 Stadium Lane",
            phone="+91-98100-11005",
            latitude=28.5432,
            longitude=77.1965,
            api_key_hash=key_hash,
        ),
    ]
    db.add_all(shops)
    db.flush()

    def make_req(name, category, brand, notes, shopper, area, lat, lng, hours_ago, status="OPEN"):
        return ProductRequest(
            product_name=name,
            normalized_name=normalize_product_name(name),
            category=category,
            brand=brand,
            notes=notes,
            shopper_name=shopper,
            area_name=area,
            latitude=lat,
            longitude=lng,
            radius_km=5.0,
            status=status,
            created_at=now - timedelta(hours=hours_ago),
        )

    requests = [
        # 1. Well-covered product with 3 competing offers (Fresh, Recent, and Stale!)
        make_req(
            "Sony WH-CH520 Headphones", "Electronics", "Sony",
            "Looking for black or blue wireless on-ear headphones today.",
            "Riya", "Main Market", 28.5450, 77.1926, 26, status="ANSWERED",
        ),
        # 2. Covered pharmacy product
        make_req(
            "Digital Thermometer", "Pharmacy", "Omron",
            "Flexible tip digital thermometer needed urgently.",
            "Amit", "Library Road", 28.5462, 77.1918, 8, status="ANSWERED",
        ),
        # 3. Covered sports item
        make_req(
            "Badminton Racket Yonex GR303", "Sports", "Yonex",
            "Need one strung racket with cover before evening match.",
            "Sneha", "Sports Complex", 28.5428, 77.1955, 16, status="ANSWERED",
        ),
        # 4. Frequently requested with ZERO local offers (4 requests!) -> Power BI Unmet Demand #1
        make_req(
            "USB-C 100W GaN Charger", "Electronics", "Anker",
            "Need a compact dual-port 100W charger for laptop.",
            "Karan", "Main Market", 28.5452, 77.1930, 52,
        ),
        make_req(
            "USB-C 100W GaN Charger", "Electronics", "UGreen",
            "Any 100W GaN charger in stock nearby?",
            "Pooja", "Metro Gate 2", 28.5522, 77.1984, 34,
        ),
        make_req(
            "USB-C 100W GaN Charger", "Electronics", "Anker",
            "Urgent travel replacement.",
            "Vikram", "Library Road", 28.5470, 77.1905, 19,
        ),
        make_req(
            "USB-C 100W GaN Charger", "Electronics", "Samsung",
            "PD 3.0 compatible 100W brick.",
            "Neha", "Ring Road", 28.5418, 77.1872, 4,
        ),
        # 5. Unmet Demand #2 (3 requests!)
        make_req(
            "Raspberry Pi 5 8GB", "Electronics", "Raspberry Pi",
            "Board only or starter kit.",
            "Rohan", "CS Block", 28.5485, 77.1915, 70,
        ),
        make_req(
            "Raspberry Pi 5 8GB", "Electronics", "Raspberry Pi",
            "Needed for college robotics project.",
            "Diya", "Main Market", 28.5459, 77.1924, 42,
        ),
        make_req(
            "Raspberry Pi 5 8GB", "Electronics", "Raspberry Pi",
            "Looking to buy locally without 3-day shipping.",
            "Arjun", "Metro Gate 2", 28.5515, 77.1992, 10,
        ),
        # 6. Unmet Demand #3 (2 requests!)
        make_req(
            "N95 Respirator Box (20pc)", "Pharmacy", "3M",
            "Individually wrapped N95 masks.",
            "Meera", "Library Road", 28.5465, 77.1912, 30,
        ),
        make_req(
            "N95 Respirator Box (20pc)", "Pharmacy", "3M",
            "Box of 20 preferred.",
            "Kabir", "Sports Complex", 28.5435, 77.1960, 6,
        ),
    ]
    db.add_all(requests)
    db.flush()

    offers = [
        # Headphones: VoltTech (fresh 18m ago, fast 14m response), CityCore (recent 5h ago, 38m), QuickMart (stale 20h ago, 95m)
        ShopOffer(
            request_id=requests[0].id,
            shop_id=shops[0].id,
            price=4490.00,
            in_stock=True,
            stock_quantity=4,
            note="Black & Blue both ready at billing counter.",
            response_minutes=14.0,
            last_confirmed_at=now - timedelta(minutes=18),
            created_at=now - timedelta(hours=25, minutes=46),
        ),
        ShopOffer(
            request_id=requests[0].id,
            shop_id=shops[1].id,
            price=4250.00,
            in_stock=True,
            stock_quantity=2,
            note="Only blue color left — lowest price.",
            response_minutes=38.0,
            last_confirmed_at=now - timedelta(hours=5),
            created_at=now - timedelta(hours=25, minutes=22),
        ),
        ShopOffer(
            request_id=requests[0].id,
            shop_id=shops[2].id,
            price=4199.00,
            in_stock=True,
            stock_quantity=1,
            note="Last piece; call before visiting.",
            response_minutes=95.0,
            last_confirmed_at=now - timedelta(hours=22),
            created_at=now - timedelta(hours=24, minutes=25),
        ),
        # Thermometer: CarePlus (fast 11m response, confirmed 25m ago)
        ShopOffer(
            request_id=requests[1].id,
            shop_id=shops[3].id,
            price=280.00,
            in_stock=True,
            stock_quantity=12,
            note="Sealed Omron MC-246 in stock.",
            response_minutes=11.0,
            last_confirmed_at=now - timedelta(minutes=25),
            created_at=now - timedelta(hours=7, minutes=49),
        ),
        # Badminton racket: Metro Sports (27m response, confirmed 90m ago)
        ShopOffer(
            request_id=requests[2].id,
            shop_id=shops[4].id,
            price=650.00,
            in_stock=True,
            stock_quantity=6,
            note="Includes free grip tape.",
            response_minutes=27.0,
            last_confirmed_at=now - timedelta(minutes=90),
            created_at=now - timedelta(hours=15, minutes=33),
        ),
        # One OUT-OF-STOCK reply on USB-C charger (proves unmet demand counts zero in-stock offers!)
        ShopOffer(
            request_id=requests[3].id,
            shop_id=shops[0].id,
            price=0.00,
            in_stock=False,
            stock_quantity=0,
            note="Sold out, restock expected next week.",
            response_minutes=19.0,
            last_confirmed_at=now - timedelta(hours=14),
            created_at=now - timedelta(hours=51, minutes=41),
        ),
    ]
    db.add_all(offers)
    db.commit()
    return True
