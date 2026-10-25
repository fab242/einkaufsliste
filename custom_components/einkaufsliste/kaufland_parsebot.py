"""Read-only adapter for Parse.bot's third-party Kaufland store promotions.

Not an official Kaufland API or a complete store-price catalogue. No product
is assigned automatically: an explicit variant -> Kaufland article number link
is required before a price can be displayed.
"""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from .shopping_planner import Offer

PARSEBOT_URL = (
    "https://api.parse.bot/scraper/e55f8db6-78ff-4b7c-ab09-dcea5a2e8b37/"
    "get_offers_by_store"
)
SOURCE_URL = (
    "https://parse.bot/marketplace/"
    "d8526014-c2b3-4d59-914b-be4f815adab5/kaufland-de-api"
)
_STORE_RE = re.compile(r"DE[0-9]{3,7}\Z")
_ARTICLE_RE = re.compile(r"[0-9]{4,12}\Z")
_NUMBER = r"([0-9]+(?:[.,][0-9]+)?)"
_PACK = re.compile(r"(?<![0-9])" + _NUMBER + r"\s*[- ]\s*(kg|ml|g|l)\b", re.I)
_PIECES = re.compile(r"(?<![0-9])([0-9]+)\s*[- ]\s*St\b", re.I)
_RANGE = re.compile(r"[0-9]+\s*[-–]\s*[0-9]+")
_MULTI = re.compile(r"[0-9]+\s*[x×]\s*[0-9]+", re.I)


def valid_store_id(value: str) -> bool:
    return isinstance(value, str) and _STORE_RE.fullmatch(value) is not None


def _quantity(label: str) -> tuple[Decimal, str] | None:
    """Parse the quantity the *shown price* applies to; reject price ranges."""
    if not isinstance(label, str) or _RANGE.search(label) or _MULTI.search(label):
        return None
    text = label.strip()
    if re.fullmatch(r"je\s+(?:Stück|St\.)", text, re.I):
        return Decimal(1), "stück"
    if re.fullmatch(r"je\s+kg", text, re.I):
        return Decimal(1000), "g"
    if re.fullmatch(r"je\s+(?:l|Liter)", text, re.I):
        return Decimal(1000), "ml"
    matches = _PACK.findall(text)
    if matches:
        # A pack may also say "8 St. = 560-g-Beutel": use the pack weight.
        amount, unit = matches[-1]
        value = Decimal(amount.replace(",", "."))
        factor = {"kg": (1000, "g"), "l": (1000, "ml"),
                  "g": (1, "g"), "ml": (1, "ml")}[unit.lower()]
        return value * factor[0], factor[1]
    pieces = _PIECES.findall(text)
    if len(pieces) == 1:
        return Decimal(pieces[0]), "stück"
    if re.fullmatch(r"je\s+100\s*g", text, re.I):
        return Decimal(100), "g"
    return None


@dataclass(frozen=True)
class Promotion:
    offer_id: str
    article_no: str
    article_name: str
    price_eur: Decimal
    quantity: Decimal
    unit: str
    price_label: str
    valid_from: date
    valid_to: date

    def as_offer(self, variant_id: str, checked_at: datetime) -> Offer:
        return Offer(
            market="kaufland", variant_id=variant_id,
            article_name=self.article_name, price_eur=self.price_eur,
            quantity=self.quantity, unit=self.unit,
            observed_at=checked_at, source=SOURCE_URL,
        )


def parse_promotions(payload: dict, store_id: str, *, today: date) -> list[Promotion]:
    """Reject errors, wrong-store payloads, future/expired prices and vague units."""
    if not valid_store_id(store_id):
        raise ValueError("Ungültige Kaufland-Filial-ID")
    if (not isinstance(payload, dict) or payload.get("status") != "success"
            or not isinstance(payload.get("data"), dict)):
        raise ValueError("Ungültige Kaufland-API-Antwort")
    data = payload["data"]
    if data.get("store_id") != store_id:
        raise ValueError("Kaufland-API hat eine andere Filiale geliefert")
    rows = data.get("products")
    if not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("Ungültige Kaufland-Angebotsliste")
    promotions = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            article_no, offer_id = row["kl_nr"], row["id"]
            if (not isinstance(article_no, str) or not _ARTICLE_RE.fullmatch(article_no)
                    or not isinstance(offer_id, str) or not offer_id.startswith("ART.")):
                continue
            if type(row.get("price")) not in (int, float, str):
                continue
            price = Decimal(str(row["price"]))
            if not price.is_finite() or price <= 0:
                continue
            start = date.fromisoformat(row["valid_from"])
            end = date.fromisoformat(row["valid_to"])
            if not start <= today <= end:
                continue
            price_label = row["unit"]
            unit = _quantity(price_label)
            if not unit or unit[0] <= 0:
                continue
            words = [part.strip() for part in (row.get("name"), row.get("subtitle"))
                     if isinstance(part, str) and part.strip()]
            if not words:
                continue
            promotions.append(Promotion(
                offer_id=offer_id, article_no=article_no,
                article_name=" · ".join(words), price_eur=price,
                quantity=unit[0], unit=unit[1], price_label=price_label,
                valid_from=start, valid_to=end,
            ))
        except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
            continue
    return promotions


def linked_offers(promotions: list[Promotion], links: dict, checked_at: datetime
                  ) -> tuple[list[Offer], dict[str, Promotion]]:
    """Only explicitly acknowledged article numbers become price offers."""
    by_no: dict[str, list[Promotion]] = {}
    for promo in promotions:
        by_no.setdefault(promo.article_no, []).append(promo)
    offers = []
    metadata = {}
    for variant_id, article_no in links.items():
        matches = by_no.get(article_no, [])
        if not isinstance(variant_id, str) or len(matches) != 1:
            continue
        offers.append(matches[0].as_offer(variant_id, checked_at))
        metadata[variant_id] = matches[0]
    return offers, metadata


async def fetch_promotions(session, api_key: str, store_id: str) -> dict:
    """One HTTPS request. Credentials are header-only, never part of URLs/logs."""
    if not valid_store_id(store_id) or not isinstance(api_key, str) or not api_key:
        raise ValueError("Kaufland-API nicht konfiguriert")
    async with session.get(
        PARSEBOT_URL, params={"store_id": store_id},
        headers={"X-API-Key": api_key, "Accept": "application/json"},
        timeout=30, allow_redirects=False,
    ) as response:
        response.raise_for_status()
        payload = await response.json(content_type="application/json")
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise ValueError("Kaufland-Anfrage ohne erfolgreiche Antwort")
    if not isinstance(payload.get("data"), dict) or payload["data"].get("store_id") != store_id:
        raise ValueError("Kaufland-Antwort ohne passende Filialkennung")
    return payload
