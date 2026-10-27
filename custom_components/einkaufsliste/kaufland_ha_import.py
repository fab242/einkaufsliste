"""Disabled-by-default bridge from verified synthetic Kaufland receipts to HA Store.

This module has no service registration, scheduler, HTTP client or credentials.
Only a future separately approved integration may call the function. Both the
HMAC receipt key and historical price rows live in ONE private, atomic HA Store
snapshot; never bridge two independently committed stores.
"""
from __future__ import annotations

import re
import secrets
import uuid

from .kaufland_de_offline import parse_synthetic
from .receipt_prices import MAX_RECORDS, MAX_ROWS, validate_receipt_line

RECEIPT_KEYS = "kaufland_import_keys"
HMAC_SECRET = "kaufland_import_hmac_secret"
TRUSTED_PRODUCTS = "kaufland_verified_products"
MAX_RECEIPT_KEYS = 3000
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _read_ledger(state: dict) -> tuple[list[str], str]:
    keys = state.get(RECEIPT_KEYS, [])
    if type(keys) is not list or len(keys) > MAX_RECEIPT_KEYS or any(
            type(key) is not str or not _HEX64.fullmatch(key) for key in keys):
        raise ValueError("Invalid persistent Kaufland receipt index")
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate entries in Kaufland receipt index")
    secret = state.get(HMAC_SECRET)
    if secret is None:
        if keys:
            raise ValueError("Receipt keys exist without their HMAC secret")
        secret = secrets.token_hex(32)
    elif type(secret) is not str or not _HEX64.fullmatch(secret):
        raise ValueError("Invalid stored HMAC key; refusing to reset it")
    return keys, secret


async def async_import_verified_receipt(preference_store, receipt: dict) -> int:
    """Atomically persist one fully verified synthetic receipt in HA storage.

    Returns the count of newly stored *package* prices; 0 means already
    imported. The in-memory state is only swapped after durable async_save
    succeeds. Serialized with other PreferenceStore writers via store.lock.

    No caller-controlled trusted product map is accepted: only a separate,
    previously verified mapping in private preference storage can authorize a
    package. This module does not provide a means to populate that map.
    """
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Invalid preference store")
        products = state.get(TRUSTED_PRODUCTS, {})
        if type(products) is not dict:
            raise ValueError("Invalid trusted products storage")
        keys, secret = _read_ledger(state)
        previews, fresh_keys = parse_synthetic(
            {"transactions": [receipt]}, secret=bytes.fromhex(secret),
            known_keys=frozenset(keys), verified_products=products,
        )
        if not fresh_keys:
            return 0
        if len(previews) != 1:
            raise ValueError("Invalid receipt preview")
        items = previews[0]["items"]
        if not 1 <= len(items) <= MAX_ROWS or not all(
                item["eligible_for_automatic_price"] for item in items):
            raise ValueError("Receipt contains unconfirmed prices or variants")
        if len(keys) >= MAX_RECEIPT_KEYS:
            raise ValueError("Receipt index full")
        existing = state.get("receipt_prices", [])
        if type(existing) is not list or len(existing) + len(items) > MAX_RECORDS:
            raise ValueError("Receipt price archive full or invalid")
        rows = []
        for item in items:
            normalized = validate_receipt_line({
                "product_code": item["ean"], "market": "kaufland",
                "price_eur": item["unit_price_eur"],
                "purchased_on": previews[0]["purchase_date"],
                "discounted": False, "store_label": "",
            })
            rows.append({**normalized, "id": uuid.uuid4().hex})
        candidate = {
            **state,
            "receipt_prices": [*existing, *rows],
            RECEIPT_KEYS: [*keys, *sorted(fresh_keys)],
            HMAC_SECRET: secret,
        }
        # Require Store(private=True, atomic_writes=True) at construction.
        # Do not replace data in RAM if writing fails.
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return len(rows)
