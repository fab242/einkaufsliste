"""Disabled-by-default Kaufland API receipt adapter — offline contract only.

NO network, OAuth, passwords, token storage, scheduled tasks, or external calls.
An explicit opt-in and a separately reviewed authentication provider are
required before any future live integration. Accept only synthetic/already
available raw response objects for validation; no recipient of user secrets.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .open_prices import valid_ean

ENABLED = False
MAX_RECEIPTS = 20
MAX_POSITIONS = 75


def fetch_receipts(*args, **kwargs):
    """Never performs a live request, even if callers supply credentials."""
    raise RuntimeError("Kaufland-API deaktiviert: kein freigegebener DE-Login/Endpoint")


def _eur_minor(value):
    """Integer minor units only; no floats and no guessed decimal scales."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Bon-API-Preis muss ganzzahlig in Cent vorliegen")
    return Decimal(value) / Decimal(100)


def normalize_synthetic_response(payload: dict) -> list[dict]:
    """Validate a bounded, documented-shaped response WITHOUT connecting.

    Only public-safe, transient preview fields are returned. Missing EANs,
    refunds, and discounts are never converted to paid unit price guesses.
    Caller must explicitly confirm product, amount and import separately.
    """
    if type(payload) is not dict or set(payload) != {"transactions"}:
        raise ValueError("Unbekanntes API-Antwortformat")
    transactions = payload["transactions"]
    if not isinstance(transactions, list) or len(transactions) > MAX_RECEIPTS:
        raise ValueError("Zu viele Bons")
    output = []
    for receipt in transactions:
        if not isinstance(receipt, dict):
            raise ValueError("Beschädigter Bon")
        if receipt.get("currency") != "EUR":
            raise ValueError("Nur EUR erlaubt")
        if receipt.get("country") != "DE":
            raise ValueError("Nur bestätigte DE-Bons erlaubt")
        positions = receipt.get("positions")
        refunds = receipt.get("refundPositions", [])
        if (not isinstance(positions, list) or len(positions) > MAX_POSITIONS
                or not isinstance(refunds, list) or len(refunds) > MAX_POSITIONS):
            raise ValueError("Unzulässige Bonpositionen")
        result = []
        for position in positions:
            if not isinstance(position, dict):
                raise ValueError("Unbekannte Position")
            name = position.get("name")
            if not isinstance(name, str) or not 1 <= len(name) <= 100:
                raise ValueError("Unzulässiger Artikeltext")
            quantity = position.get("quantity")
            if type(quantity) is not int or not 1 <= quantity <= 100:
                raise ValueError("Gewichtsware und unklare Einheiten nicht übernehmen")
            if position.get("quantityUnit") not in ("", None, "ST", "Stück"):
                raise ValueError("Unbekannte Packungseinheit")
            unit = _eur_minor(position.get("unitPrice"))
            total = _eur_minor(position.get("total"))
            if unit <= 0 or total != unit * quantity:
                raise ValueError("Bonsumme / Mengenpreis nicht konsistent")
            code = position.get("gtin")
            code = code if valid_ean(code) else None
            result.append({
                "name": name,
                "quantity": quantity,
                "product_code": code,
                "gross_unit_eur": str(unit),
                "total_eur": str(total),
                "requires_manual_confirmation": True,
            })
        output.append({
            "positions": result,
            "refund_count": len(refunds),
            "has_discounts_or_refunds": bool(refunds or
                receipt.get("saving") or receipt.get("discounts")),
        })
    return output
