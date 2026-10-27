"""Offline-only German Kaufland receipt parsing and duplicate detection.

No HTTP, authentication, token handling, scheduling, disk access or HA calls.
The input contract is synthetic; real DE API compatibility is unverified.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
import hashlib
import hmac
import json
import re

MAX_RECEIPTS = 20
MAX_ITEMS = 75
MAX_BYTES = 256_000
_EAN = re.compile(r"^[0-9]{8}$|^[0-9]{13}$")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


def _valid_ean(code: object) -> bool:
    if not isinstance(code, str) or not _EAN.fullmatch(code):
        return False
    digits = [int(c) for c in code]
    check = (10 - sum(n * (3 if (len(digits) - 2 - i) % 2 == 0 else 1)
                      for i, n in enumerate(digits[:-1])) % 10) % 10
    return check == digits[-1]


def _cents(value: object) -> int:
    if type(value) is not int or value < 0 or value > 100_000_000:
        raise ValueError("Invalid integer minor-unit EUR amount")
    return value


def _day(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Invalid purchase date")
    parsed = date.fromisoformat(value)
    if parsed > datetime.now().date():
        raise ValueError("Future purchase date")
    return parsed.isoformat()


def duplicate_key(receipt_id: str, *, secret: bytes) -> str:
    """HMAC receipt identifier to avoid storing personal receipt IDs.

    Caller provides and privately retains a random secret; losing it invalidates
    prior keys. This function never stores secrets or state.
    """
    if not isinstance(receipt_id, str) or not _ID.fullmatch(receipt_id):
        raise ValueError("Invalid receipt id")
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("A private 32-byte-or-longer key is required")
    return hmac.new(secret, b"kaufland-de-receipt-v1:" + receipt_id.encode(),
                    hashlib.sha256).hexdigest()


def parse_synthetic(payload: object, *, secret: bytes,
                    known_keys: frozenset[str] = frozenset()) -> tuple[list[dict], frozenset[str]]:
    """Return safe preview and new HMAC keys; never commit imports.

    A caller must persist the returned keys atomically *with* its confirmed
    import to prevent double imports. Unknown/discounted items need review.
    """
    if not isinstance(known_keys, frozenset) or not all(
            isinstance(k, str) and re.fullmatch(r"[0-9a-f]{64}", k) for k in known_keys):
        raise ValueError("Invalid known keys")
    if not isinstance(payload, dict) or set(payload) != {"transactions"}:
        raise ValueError("Unexpected transaction envelope")
    if len(json.dumps(payload, ensure_ascii=False, default=str).encode()) > MAX_BYTES:
        raise ValueError("Payload exceeds offline size bound")
    receipts = payload["transactions"]
    if not isinstance(receipts, list) or len(receipts) > MAX_RECEIPTS:
        raise ValueError("Invalid receipt count")
    previews = []
    new_keys: set[str] = set()
    for receipt in receipts:
        if not isinstance(receipt, dict):
            raise ValueError("Invalid receipt")
        if receipt.get("country") != "DE" or receipt.get("currency") != "EUR":
            raise ValueError("Only DE/EUR receipts are accepted")
        key = duplicate_key(receipt.get("id"), secret=secret)
        if key in new_keys:
            raise ValueError("Duplicate within payload")
        new_keys.add(key)
        if key in known_keys:
            continue
        purchase_date = _day(receipt.get("date"))
        positions = receipt.get("positions")
        refunds = receipt.get("refundPositions", [])
        if not isinstance(positions, list) or len(positions) > MAX_ITEMS or not isinstance(refunds, list):
            raise ValueError("Invalid positions")
        if len(refunds) > MAX_ITEMS:
            raise ValueError("Too many refunds")
        items = []
        for p in positions:
            if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not (1 <= len(p["name"]) <= 100):
                raise ValueError("Invalid item name")
            qty = p.get("quantity")
            if type(qty) is not int or not (1 <= qty <= 100):
                raise ValueError("Unverified quantity")
            unit = p.get("quantityUnit")
            if unit not in (None, "", "ST", "Stück"):
                raise ValueError("Unverified unit")
            unit_cents = _cents(p.get("unitPrice"))
            total_cents = _cents(p.get("total"))
            if unit_cents == 0 or unit_cents * qty != total_cents:
                raise ValueError("Inconsistent totals")
            ean = p.get("gtin")
            verified_ean = ean if _valid_ean(ean) else None
            discounted = bool(receipt.get("saving") or receipt.get("discounts") or p.get("discounts"))
            items.append({
                "name": p["name"], "quantity": qty,
                "ean": verified_ean,
                "unit_price_eur": str(Decimal(unit_cents) / 100),
                "total_eur": str(Decimal(total_cents) / 100),
                "eligible_for_automatic_price": bool(verified_ean and not discounted and not refunds),
                "requires_confirmation": not bool(verified_ean and not discounted and not refunds),
            })
        # Opaque HMAC key is returned, never the identifying receipt number.
        previews.append({"duplicate_key": key, "purchase_date": purchase_date,
                         "items": items, "has_refunds": bool(refunds)})
    return previews, frozenset(new_keys - known_keys)
