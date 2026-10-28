"""Explicit, atomic reset of all price-related data in the private HA Store.

Kept: shopping list, favourites, market selection, config entry options and
the local HMAC secret. Removed: everything that maps items to products,
offers or EANs and every stored (receipt) price incl. duplicate registers.
No network access; only callable through an authenticated HA service with
an explicit ``confirm: true``.
"""
from __future__ import annotations

RESET_KEYS = (
    "receipt_prices",               # historical bon/receipt prices
    "kaufland_receipt_hashes",      # PDF-bon duplicate register
    "kaufland_import_keys",         # offline kaufland.de duplicate register
    "kaufland_receipt_text_ean",    # remembered bon text -> EAN
    "kaufland_receipt_text_item",   # remembered bon text -> list item
    "item_receipt_prices",          # bon prices per shopping-list name
    "item_selections",              # product/market chosen per list item
    "choices",                      # catalogue variant per list item
    "barcode_links",                # catalogue variant -> EAN
    "kaufland_offer_links",         # catalogue variant -> Kaufland offer
    "kaufland_verified_products",   # confirmed Kaufland packages
)


def _count(value: object) -> int:
    return len(value) if isinstance(value, (dict, list)) else (0 if value is None else 1)


def reset_candidate(state: object) -> tuple[dict, dict]:
    """Return (new_state, removed_counts) without mutating ``state``."""
    if type(state) is not dict:
        raise ValueError("Ungültiger lokaler Datenspeicher")
    removed = {key: _count(state[key]) for key in RESET_KEYS if key in state}
    candidate = {k: v for k, v in state.items() if k not in RESET_KEYS}
    candidate["choices"] = {}  # default shape expected at setup
    return candidate, removed


async def async_reset_price_data(preference_store, *, confirm: bool) -> dict:
    """Atomically wipe price-related keys; in-memory state only after save."""
    if confirm is not True:
        raise ValueError("Zurücksetzen nur mit confirm: true")
    async with preference_store.lock:
        candidate, removed = reset_candidate(preference_store.data)
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return removed
