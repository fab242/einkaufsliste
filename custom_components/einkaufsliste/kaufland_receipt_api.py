"""Disabled-by-default, offline contract adapter for *unofficial* Kaufland JSON.

NO authentication, tokens, endpoints, schedulers, network I/O or HA wiring.
A future separately approved connector may inject an explicitly authorized
read-only transport. Current usage is synthetic fixture normalization only.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from .open_prices import valid_ean

MAX_API_RECEIPTS = 20
MAX_API_LINES = 50


def _money_minor(value):
    """Return exact EUR amount from integer cents, never binary floats."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError("Ungültiger Cent-Betrag")
    digits = str(value)
    if not digits.lstrip("-").isdigit() or len(digits) > 10:
        raise ValueError("Ungültiger Cent-Betrag")
    return Decimal(int(digits)) / Decimal(100)


def normalize_transactions(payload):
    """Validate a strictly bounded, already-authorized response shape.

    No source-specific ID, receipt payload or customer data gets persisted.
    Unverifiable GTINs stay unmatched. Refunds, discounts and deposits are
    deliberately excluded from automatic historical-price candidates.
    """
    if not isinstance(payload, list) or len(payload) > MAX_API_RECEIPTS:
        raise ValueError("Ungültige oder zu große Transaktionsantwort")
    result = []
    for receipt in payload:
        if not isinstance(receipt, dict) or receipt.get("currency") != "EUR":
            raise ValueError("Nur Euro-Bons mit bekanntem Schema zulässig")
        timestamp = receipt.get("timestamp")
        if not isinstance(timestamp, str) or len(timestamp) < 10:
            raise ValueError("Kaufdatum fehlt")
        try:
            when = date.fromisoformat(timestamp[:10])
        except ValueError:
            raise ValueError("Kaufdatum ungültig") from None
        if when > date.today() or (date.today() - when).days > 3650:
            raise ValueError("Kaufdatum außerhalb des erlaubten Zeitraums")
        positions = receipt.get("positions")
        refunds = receipt.get("refundPositions", [])
        if (not isinstance(positions, list) or not isinstance(refunds, list)
                or len(positions) + len(refunds) > MAX_API_LINES):
            raise ValueError("Zu viele oder ungültige Bonpositionen")
        rows = []
        # Incoming receipt totals and coupon fields are not assumed to describe
        # the actual discounted unit price. Every API-derived row is preview-only.
        for is_refund, items in ((False, positions), (True, refunds)):
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError("Bonposition ungültig")
                name = item.get("name")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
                    raise ValueError("Artikelname ungültig")
                code = item.get("gtin")
                qty = item.get("quantity")
                if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 100:
                    raise ValueError("Artikelmenge ungültig")
                gross = _money_minor(item.get("total"))
                each = gross / qty
                excluded = (is_refund or gross <= 0 or
                            any(term in name.casefold() for term in
                                ("pfand", "leergut", "gutschein", "storno")) or
                            each != each.quantize(Decimal(".01")))
                rows.append({
                    "name": name.strip(), "product_code": code if valid_ean(code) else "",
                    "quantity": qty, "line_total_eur": format(gross, ".2f"),
                    "price_eur": "" if excluded else format(each, ".2f"),
                    "requires_review": True, "excluded": excluded,
                })
        result.append({"purchased_on": when.isoformat(), "products": rows})
    return result


class KauflandReceiptApiAdapter:
    """Explicitly gated adapter; no real authentication or networking."""

    def __init__(self, *, enabled=False):
        self.enabled = enabled

    async def fetch_with_transport(self, transport, *, limit=10):
        """Only a caller-supplied transport can return data; no built-in client."""
        if not self.enabled:
            raise PermissionError("Kaufland-API-Adapter ist deaktiviert")
        if (isinstance(limit, bool) or not isinstance(limit, int)
                or not 1 <= limit <= MAX_API_RECEIPTS or
                not callable(transport)):
            raise ValueError("Ungültiger oder fehlender Lesetransport")
        payload = await transport(limit=limit)
        rows = normalize_transactions(payload)
        if len(rows) > limit:
            raise ValueError("Mehr Bons geliefert als angefordert")
        return rows
