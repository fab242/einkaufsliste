"""Strict parser for third-party HTTPS feeds of already VERIFIED retailer offers.

This is a transport adapter, not a product matcher or a claim of official
API support. A feed publisher must verify exact product/variant mapping.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from .shopping_planner import Offer, MARKETS


def validate_feed_url(url: str) -> str:
    if not url:
        return ""
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("Preisquelle muss eine HTTPS-URL ohne Zugangsdaten sein")
    return url


def parse_offers(data: dict, markets: tuple[str, ...]) -> list[Offer]:
    """Only accept verified offers with ISO timestamp, source and explicit unit."""
    if not isinstance(data, dict) or not isinstance(data.get("offers"), list):
        raise ValueError("Preisfeed benötigt eine 'offers'-Liste")
    result = []
    for row in data["offers"][:1000]:
        if not isinstance(row, dict) or row.get("verified") is not True:
            continue
        try:
            if row.get("market") not in markets or row["market"] not in MARKETS:
                continue
            observed = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
            result.append(Offer(
                market=row["market"], variant_id=row["variant_id"],
                article_name=row["article_name"], price_eur=Decimal(str(row["price_eur"])),
                quantity=Decimal(str(row["quantity"])), unit=row["unit"],
                observed_at=observed, source=validate_feed_url(row["source"]),
            ))
        except (KeyError, TypeError, ValueError, InvalidOperation, AttributeError):
            continue
    return result
