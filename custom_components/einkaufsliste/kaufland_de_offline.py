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


def _discount_total(value: object) -> int:
    """Explicit synthetic reductions, separately stated in integer cents."""
    if value is None:
        return 0
    if type(value) is not list or len(value) > MAX_ITEMS:
        raise ValueError("Unsupported discount representation")
    amount = 0
    for row in value:
        if type(row) is not dict or set(row) != {"amount"}:
            raise ValueError("Unknown discount fields")
        cents = _cents(row["amount"])
        if cents == 0:
            raise ValueError("Zero discount")
        amount += cents
    return amount


def _package(value: object) -> tuple[int, str] | None:
    if value is None:
        return None
    if type(value) is not dict or set(value) != {"quantity", "unit"}:
        raise ValueError("Unsupported package")
    qty, unit = value["quantity"], value["unit"]
    if type(qty) is not int or not 1 <= qty <= 1_000_000:
        raise ValueError("Invalid package quantity")
    if unit not in ("g", "ml", "Stück"):
        raise ValueError("Invalid package unit")
    return qty, unit


def _trusted(verified_products: object) -> dict:
    """Only explicitly confirmed exact variants may produce eligible prices."""
    if type(verified_products) is not dict or len(verified_products) > MAX_ITEMS:
        raise ValueError("Invalid trusted product map")
    normalized = {}
    for ean, product in verified_products.items():
        if not _valid_ean(ean) or type(product) is not dict or set(product) != {
                "variant_id", "pack_quantity", "pack_unit"}:
            raise ValueError("Invalid trusted product")
        variant = product["variant_id"]
        if type(variant) is not str or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", variant):
            raise ValueError("Invalid trusted variant id")
        pack = _package({"quantity": product["pack_quantity"], "unit": product["pack_unit"]})
        normalized[ean] = (variant, pack)
    return normalized


def _position(row: object) -> tuple[dict, int, int, bool, tuple[int, str] | None]:
    if type(row) is not dict or type(row.get("name")) is not str or not (1 <= len(row["name"]) <= 100):
        raise ValueError("Invalid item name")
    qty = row.get("quantity")
    if type(qty) is not int or not 1 <= qty <= 100:
        raise ValueError("Unverified quantity")
    if row.get("quantityUnit") not in (None, "", "ST", "Stück"):
        raise ValueError("Unverified unit")
    unit_cents = _cents(row.get("unitPrice"))
    total_cents = _cents(row.get("total"))
    if unit_cents == 0 or total_cents == 0:
        raise ValueError("Zero unit price or total")
    discount = _discount_total(row.get("discounts"))
    if unit_cents * qty - discount != total_cents:
        raise ValueError("Quantity, position total or item discount mismatch")
    ean = row.get("gtin")
    good_ean = ean if _valid_ean(ean) else None
    pack = _package(row.get("package"))
    fields = {"name", "quantity", "quantityUnit", "unitPrice", "total",
              "gtin", "package", "discounts"}
    safe_fields = not (set(row) - fields)
    out = {"name": row["name"], "quantity": qty, "ean": good_ean,
           "unit_price_eur": str((Decimal(unit_cents) / 100).quantize(Decimal("0.01"))),
           "total_eur": str((Decimal(total_cents) / 100).quantize(Decimal("0.01"))),
           "unit_price_cents": unit_cents}
    return out, total_cents, discount, safe_fields, pack


def parse_synthetic(payload: object, *, secret: bytes,
                    known_keys: frozenset[str] = frozenset(),
                    verified_products: dict | None = None) -> tuple[list[dict], frozenset[str]]:
    """Offline preview, never a live read or direct Home Assistant write.

    Compatibility: legacy synthetic receipts without a sum still parse but
    are *never* price eligible. Only exact trusted EAN+package variants with
    a cent-exact reconciled receipt and no discounts/refunds are eligible.
    """
    if not isinstance(known_keys, frozenset) or not all(
            isinstance(k, str) and re.fullmatch(r"[0-9a-f]{64}", k) for k in known_keys):
        raise ValueError("Invalid known keys")
    catalog = _trusted({} if verified_products is None else verified_products)
    if type(payload) is not dict or set(payload) != {"transactions"}:
        raise ValueError("Unexpected transaction envelope")
    try:
        data_size = len(json.dumps(payload, ensure_ascii=False, allow_nan=False).encode())
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid JSON payload") from exc
    if data_size > MAX_BYTES:
        raise ValueError("Payload exceeds offline size bound")
    receipts = payload["transactions"]
    if type(receipts) is not list or len(receipts) > MAX_RECEIPTS:
        raise ValueError("Invalid receipt count")
    previews = []
    new_keys: set[str] = set()
    for receipt in receipts:
        if type(receipt) is not dict:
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
        if type(positions) is not list or len(positions) > MAX_ITEMS or type(refunds) is not list:
            raise ValueError("Invalid positions")
        if len(refunds) > MAX_ITEMS:
            raise ValueError("Too many refunds")
        unknown_receipt_fields = set(receipt) - {
            "id", "country", "currency", "date", "positions",
            "refundPositions", "sum", "saving", "discounts"}
        receipt_discounts = _discount_total(receipt.get("discounts"))
        saving = _cents(receipt["saving"]) if "saving" in receipt else None
        items = []
        position_net = 0
        item_discounts = 0
        safe_positions = True
        for row in positions:
            item, net, discounted, safe, pack = _position(row)
            position_net += net
            item_discounts += discounted
            safe_positions = safe_positions and safe
            ean = item["ean"]
            matched = catalog.get(ean)
            match = matched is not None and matched[1] == pack and pack is not None
            item["verified_variant_id"] = matched[0] if match else None
            item["package_verified"] = bool(match)
            items.append(item)
        refund_net = 0
        refund_complete = True
        for row in refunds:
            # Legacy refund markers can still be previewed, but never reconciled.
            if type(row) is not dict or not {"name", "quantity", "unitPrice", "total"} <= set(row):
                refund_complete = False
                continue
            _, net, _, safe, _ = _position(row)
            refund_net += net
            refund_complete = refund_complete and safe
        discounts_total = receipt_discounts + item_discounts
        savings_known = saving in (None, discounts_total)
        # An aggregate saving without itemized evidence cannot be allocated.
        if saving not in (None, 0) and discounts_total == 0:
            savings_known = False
        if "sum" in receipt:
            receipt_total = _cents(receipt["sum"])
            if refund_complete and savings_known and not unknown_receipt_fields and safe_positions:
                if receipt_total != position_net - refund_net - receipt_discounts:
                    raise ValueError("Receipt total does not reconcile to positions and discounts")
        else:
            receipt_total = None
        reconciled = bool(receipt_total is not None and refund_complete and savings_known
                          and not unknown_receipt_fields and safe_positions)
        has_discounts = bool(discounts_total or (saving or 0))
        safe_receipt = reconciled and not has_discounts and not refunds
        for item in items:
            eligible = bool(safe_receipt and item["package_verified"])
            item["eligible_for_automatic_price"] = eligible
            item["requires_confirmation"] = not eligible
        previews.append({
            "duplicate_key": key, "purchase_date": purchase_date,
            "items": items, "has_refunds": bool(refunds),
            "has_discounts": has_discounts, "reconciled": reconciled,
            "receipt_total_eur": (str((Decimal(receipt_total) / 100).quantize(Decimal("0.01")))
                                  if receipt_total is not None else None)
        })
    return previews, frozenset(new_keys - known_keys)
