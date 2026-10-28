"""Confirm already parsed, pending Kaufland PDF positions: no second upload.

Use one shared private, atomic HA Store snapshot for historical package prices
and receipt fingerprint. Never store PDF bytes, raw receipt text or shopper IDs.
"""
from __future__ import annotations
import json
import re
from .kaufland_receipt import confirmed_rows
from .open_prices import valid_ean
from .receipt_prices import append_receipts

_MAX_HASHES = 3000
_HASH = re.compile(r"[0-9a-f]{64}")
# Exact bon text -> EAN the user explicitly confirmed before. Used only as a
# pre-filled suggestion; every import still needs the user's confirmation.
TEXT_EAN = "kaufland_receipt_text_ean"
MAX_TEXT_EAN = 500


def receipt_text_key(name: object) -> str | None:
    """Normalise a bon line text (case and whitespace only, no fuzzy match)."""
    if type(name) is not str:
        return None
    key = " ".join(name.casefold().split())
    return key if 1 <= len(key) <= 100 else None


def read_text_ean(state: object) -> dict:
    mapping = state.get(TEXT_EAN, {}) if type(state) is dict else {}
    if type(mapping) is not dict:
        return {}
    return {k: v for k, v in mapping.items()
            if receipt_text_key(k) == k and valid_ean(v)}


def with_suggestions(items: list, state: object) -> list:
    """Copy of parsed bon items with ``suggested_code`` from exact earlier matches."""
    mapping = read_text_ean(state)
    out = []
    for item in items:
        code = mapping.get(receipt_text_key(item.get("name"))) if item.get("eligible") else None
        out.append({**item, "suggested_code": code if code and not item.get("product_code") else None})
    return out


def prepare_pending_confirmation(pending: dict, fingerprint: str, selections_json: str,
                                 known_hashes: object) -> list[dict]:
    if type(fingerprint) is not str or _HASH.fullmatch(fingerprint) is None:
        raise ValueError("Ungültiger Bon-Fingerprint")
    if type(known_hashes) is not list or len(known_hashes) >= _MAX_HASHES or any(
            type(digest) is not str or _HASH.fullmatch(digest) is None for digest in known_hashes):
        raise ValueError("Ungültiges oder volles Bon-Dublettenregister")
    if fingerprint in known_hashes:
        raise ValueError("Bon wurde bereits importiert")
    if type(pending) is not dict or type(pending.get("items")) is not list:
        raise ValueError("Bon ist nicht mehr in der Vorschau vorhanden")
    if type(selections_json) is not str or len(selections_json) > 15000:
        raise ValueError("Bestätigungsdaten ungültig")
    try:
        selections = json.loads(selections_json)
    except (ValueError, TypeError) as exc:
        raise ValueError("Ungültiges Bestätigungs-JSON") from exc
    preview = {
        "items": pending["items"],
        "purchased_on": pending["bon_date"],
        "manual_price_required": pending["manual_price_required"],
    }
    # Receipt parser requires explicit EAN and final paid per-package price.
    return confirmed_rows(preview, selections)


async def async_commit_pending(preference_store, pending: dict, fingerprint: str,
                               selections_json: str) -> int:
    """Atomic archive append + receipt SHA index. Call under a single HA service."""
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Ungültiger Store")
        hashes = state.get("kaufland_receipt_hashes", [])
        rows = prepare_pending_confirmation(pending, fingerprint, selections_json, hashes)
        candidate = dict(state)
        count = append_receipts(candidate, rows)
        candidate["kaufland_receipt_hashes"] = [*hashes, fingerprint]
        # Remember exactly confirmed bon text -> EAN pairs (most recent last).
        mapping = read_text_ean(state)
        for selection in json.loads(selections_json):
            key = receipt_text_key(pending["items"][selection["index"]].get("name"))
            if key:
                mapping.pop(key, None)
                mapping[key] = selection["product_code"]
        candidate[TEXT_EAN] = dict(list(mapping.items())[-MAX_TEXT_EAN:])
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return count
