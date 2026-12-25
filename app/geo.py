"""Distance calculations and stock confirmation freshness helpers."""

from datetime import datetime
import math
import re

from app.models import utcnow


def normalize_product_name(name: str) -> str:
    """Group slightly different spellings of the same product for unmet-demand SQL reports."""
    cleaned = re.sub(r"[^a-z0-9\s]", "", (name or "").lower())
    return " ".join(cleaned.split())


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def stock_freshness(last_confirmed_at: datetime, now: datetime | None = None) -> tuple[str, int, str]:
    """Return (status_label, minutes_ago, human_text) for how recently stock was confirmed."""
    ref = now or utcnow()
    minutes_ago = max(0, int((ref - last_confirmed_at).total_seconds() // 60))

    if minutes_ago < 60:
        label = "FRESH"
        human = f"{minutes_ago}m ago" if minutes_ago > 0 else "just now"
    elif minutes_ago <= 120:
        label = "FRESH"
        hours = minutes_ago // 60
        mins = minutes_ago % 60
        human = f"{hours}h {mins}m ago"
    elif minutes_ago <= 720:  # up to 12 hours
        label = "RECENT"
        human = f"{minutes_ago // 60}h ago"
    else:
        label = "STALE"
        days = minutes_ago // 1440
        human = f"{days}d ago" if days >= 1 else f"{minutes_ago // 60}h ago"

    return label, minutes_ago, human
