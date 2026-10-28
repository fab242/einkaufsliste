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
from .product_picker import selection_key

_MAX_HASHES = 3000
_HASH = re.compile(r"[0-9a-f]{64}")
# Exact bon text -> EAN the user explicitly confirmed before. Used only as a
# pre-filled suggestion; every import still needs the user's confirmation.
TEXT_EAN = "kaufland_receipt_text_ean"
# Exact bon text -> shopping-list item name confirmed by the user before.
TEXT_ITEM = "kaufland_receipt_text_item"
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


def read_text_item(state: object) -> dict:
    """Return the bon-text → shopping-list-item mapping from store state."""
    mapping = state.get(TEXT_ITEM, {}) if type(state) is dict else {}
    if type(mapping) is not dict:
        return {}
    return {k: v for k, v in mapping.items()
            if receipt_text_key(k) == k and isinstance(v, str) and v.strip()}


def with_suggestions(items: list, state: object) -> list:
    """Copy of parsed bon items with ``suggested_code`` and ``suggested_item``."""
    mapping_ean = read_text_ean(state)
    mapping_item = read_text_item(state)
    out = []
    for item in items:
        key = receipt_text_key(item.get("name")) if item.get("eligible") else None
        code = mapping_ean.get(key) if (key and not item.get("product_code")) else None
        suggested_item = mapping_item.get(key) if key else None
        out.append({
            **item,
            "suggested_code": code if code else None,
            "suggested_item": suggested_item,
        })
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
    # Receipt parser requires exactly {index, product_code, price_eur} – strip optional fields.
    stripped = [{k: s[k] for k in ("index", "product_code", "price_eur") if k in s}
                for s in selections if isinstance(s, dict)]
    return confirmed_rows(preview, stripped)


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
        # Remember exactly confirmed bon text -> EAN and bon text -> item pairs.
        mapping_ean = read_text_ean(state)
        mapping_item = read_text_item(state)
        item_selections = dict(state.get("item_selections", {}))
        for selection in json.loads(selections_json):
            bon_item = pending["items"][selection["index"]]
            key = receipt_text_key(bon_item.get("name"))
            ean = selection["product_code"]
            if key:
                mapping_ean.pop(key, None)
                mapping_ean[key] = ean
            # Optional: user chose a shopping-list item to link this EAN to.
            item_name = selection.get("item")
            if isinstance(item_name, str):
                item_name = item_name.strip()[:160]
            if item_name:
                # Link the shopping-list item → EAN so the coordinator finds the price.
                sel_key = selection_key(item_name)
                if sel_key:
                    bon_text = str(bon_item.get("name", ""))[:160]
                    item_selections[sel_key] = {
                        "market": "kaufland",
                        "article_no": "",
                        "product_code": ean,
                        "article_name": bon_text,
                        "product_source": "receipt",
                    }
                # Remember the mapping for next time (most recent last).
                if key:
                    mapping_item.pop(key, None)
                    mapping_item[key] = item_name
        candidate[TEXT_EAN] = dict(list(mapping_ean.items())[-MAX_TEXT_EAN:])
        candidate[TEXT_ITEM] = dict(list(mapping_item.items())[-MAX_TEXT_EAN:])
        candidate["item_selections"] = item_selections
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return count
