"""Local, explicit receipt price archive. No receipt scans or personal data leave HA.

Each row is one confirmed GTIN, merchant and paid package price.
Never treat a receipt as a current shelf or store-availability quote.
"""
import json
import uuid
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from .open_prices import valid_ean

MARKETS = frozenset({"kaufland", "dm", "aldi", "nahkauf"})
MAX_ROWS = 50
MAX_RECORDS = 3000
MAX_IMPORT_CHARS = 30000
MAX_AGE_DAYS = 3650
FIELDS = frozenset({
    "product_code", "market", "price_eur", "purchased_on",
    "discounted", "store_label",
})


def validate_receipt_line(row, *, today=None):
    """Reject receipt images, free-form personal data and unconfirmed products."""
    if not isinstance(row, dict) or set(row) - FIELDS:
        raise ValueError("Nur Produkt-EAN, Markt, Preis, Datum und Bon-Metadaten erlaubt")
    market = row.get("market")
    code = row.get("product_code")
    if market not in MARKETS or not valid_ean(code):
        raise ValueError("Gültigen Markt und exakte EAN-8/EAN-13 angeben")
    value = row.get("price_eur")
    if isinstance(value, bool):
        raise ValueError("Ungültiger Bonpreis")
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Ungültiger Bonpreis") from None
    if (not price.is_finite() or price <= 0 or price > 10000
            or price != price.quantize(Decimal("0.01"))):
        raise ValueError("Bonpreis muss positiv sein und höchstens zwei Dezimalstellen haben")
    purchased_on = row.get("purchased_on")
    if (not isinstance(purchased_on, str) or len(purchased_on) != 10
            or purchased_on[4] != "-" or purchased_on[7] != "-"):
        raise ValueError("Kaufdatum muss YYYY-MM-DD sein")
    try:
        when = date.fromisoformat(purchased_on)
    except ValueError:
        raise ValueError("Kaufdatum muss YYYY-MM-DD sein") from None
    today = today or date.today()
    if not timedelta(0) <= today - when <= timedelta(days=MAX_AGE_DAYS):
        raise ValueError("Kaufdatum liegt in der Zukunft oder zu weit zurück")
    discounted = row.get("discounted", False)
    if type(discounted) is not bool:
        raise ValueError("discounted muss true oder false sein")
    store_label = row.get("store_label", "")
    if (not isinstance(store_label, str) or len(store_label) > 80
            or any(ord(c) < 32 or ord(c) == 127 for c in store_label)):
        raise ValueError("Ungültige Filialbezeichnung")
    return {
        "product_code": code, "market": market,
        "price_eur": format(price, ".2f"), "purchased_on": when.isoformat(),
        "discounted": discounted, "store_label": store_label.strip(),
    }


def parse_receipt_import(text, *, today=None):
    """Accept an explicitly prepared JSON array, never a full PDF or eBon body."""
    if not isinstance(text, str) or len(text) > MAX_IMPORT_CHARS:
        raise ValueError("Bon-JSON zu groß")
    try:
        rows = json.loads(text)
    except (TypeError, ValueError):
        raise ValueError("Bon-Import benötigt ein JSON-Array") from None
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("Bon-Import benötigt 1 bis 50 Zeilen")
    return [validate_receipt_line(row, today=today) for row in rows]


def append_receipts(storage, rows):
    """Atomically extend a HA Store mapping after all rows were validated."""
    existing = storage.get("receipt_prices", [])
    if not isinstance(existing, list) or len(existing) + len(rows) > MAX_RECORDS:
        raise ValueError("Bonpreis-Archiv voll oder ungültig")
    if not rows:
        raise ValueError("Keine Bonpositionen")
    prepared = [{**item, "id": uuid.uuid4().hex} for item in rows]
    storage["receipt_prices"] = [*existing, *prepared]
    return len(prepared)


def remove_receipt(storage, receipt_id):
    """Explicit correction of a single archived receipt record."""
    if not isinstance(receipt_id, str) or len(receipt_id) != 32:
        raise ValueError("Ungültige Bonpreis-ID")
    existing = storage.get("receipt_prices", [])
    if not isinstance(existing, list):
        raise ValueError("Bonpreis-Archiv ungültig")
    remaining = [v for v in existing if not isinstance(v, dict)
                 or v.get("id") != receipt_id]
    if len(remaining) == len(existing):
        return False
    storage["receipt_prices"] = remaining
    return True


def list_receipt_prices(storage, *, product_code, market=None):
    """Return bounded private receipt IDs for explicit user correction."""
    if not valid_ean(product_code) or market is not None and market not in MARKETS:
        raise ValueError("Ungültige EAN oder Händler")
    items = storage.get("receipt_prices", [])
    if not isinstance(items, list):
        return []
    matches = [dict(row) for row in items if isinstance(row, dict)
               and row.get("product_code") == product_code
               and (market is None or row.get("market") == market)]
    return sorted(matches, key=lambda row: (
        row.get("purchased_on", ""), row.get("id", "")), reverse=True)[:50]


def latest_receipt_price(storage, *, product_code, market):
    """Read a labelled historical price only for the exact selected GTIN/market."""
    rows = storage.get("receipt_prices", [])
    if not isinstance(rows, list) or not valid_ean(product_code) or market not in MARKETS:
        return None
    matched = [
        row for row in rows if isinstance(row, dict)
        and row.get("product_code") == product_code and row.get("market") == market
        and isinstance(row.get("purchased_on"), str)
    ]
    if not matched:
        return None
    row = max(matched, key=lambda x: (x["purchased_on"], x.get("id", "")))
    day = row["purchased_on"]
    warning = ("Eigener Bonpreis vom " + day
               + " (historisch, kein heutiger Regalpreis)")
    if row.get("discounted"):
        warning += "; rabattierter Kauf"
    return {
        "status": "priced", "market": market,
        "price_eur": row["price_eur"],
        "price_origin": "personal_receipt_history",
        "observed_date": day,
        "price_warning": warning,
        "receipt_discounted": bool(row.get("discounted")),
        "store_label": row.get("store_label", ""),
        "quantity": "1", "unit": "stück",
    }
