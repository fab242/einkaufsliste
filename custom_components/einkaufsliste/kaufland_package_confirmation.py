"""Explicit offline-safe Kaufland EAN/package confirmation for HA's private Store.

Only HA's authenticated services can call the functions registered elsewhere.
No network requests, credentials, receipt import or background jobs.
The confirmation means a human verified this precise identity, not that an
external catalogue or a synthetic receipt is trustworthy by itself.
"""
from __future__ import annotations

from .kaufland_de_offline import _valid_ean, _trusted, MAX_ITEMS
from .product_catalog import DEFAULT_CATALOG

TRUSTED_PRODUCTS = "kaufland_verified_products"
VARIANTS = {variant.id: variant.name for variant in DEFAULT_CATALOG.variants}


def _read_confirmed(state: dict) -> dict:
    if type(state) is not dict:
        raise ValueError("Ungültiger lokaler Datenspeicher")
    mapping = state.get(TRUSTED_PRODUCTS, {})
    # Fail closed on corrupted or oversized mappings, never reset silently.
    _trusted(mapping)
    if type(mapping) is not dict:
        raise ValueError("Ungültige bestätigte Produkte")
    for product in mapping.values():
        if product["variant_id"] not in VARIANTS:
            raise ValueError("Unbekannte bestätigte Produktvariante")
    return mapping


def list_confirmations(state: dict) -> dict:
    confirmed = _read_confirmed(state)
    return {
        "variants": [
            {"variant_id": variant.id, "name": variant.name}
            for variant in DEFAULT_CATALOG.variants
        ],
        "confirmed": [
            {"product_code": code, **product}
            for code, product in sorted(confirmed.items())
        ],
    }


def validate_confirmation(product_code: object, variant_id: object,
                          pack_quantity: object, pack_unit: object,
                          *, confirmed: object) -> dict:
    if confirmed is not True:
        raise ValueError("EAN und Packungsgröße müssen ausdrücklich bestätigt werden")
    if not _valid_ean(product_code):
        raise ValueError("Gültige EAN-8 oder EAN-13 mit Prüfziffer erforderlich")
    if type(variant_id) is not str or variant_id not in VARIANTS:
        raise ValueError("Nur eine vorhandene Produktvariante auswählen")
    if type(pack_quantity) is not int or not 1 <= pack_quantity <= 1_000_000:
        raise ValueError("Packungsmenge muss eine positive ganze Zahl sein")
    if pack_unit not in ("g", "ml", "Stück"):
        raise ValueError("Unbekannte Packungseinheit")
    product = {"variant_id": variant_id, "pack_quantity": pack_quantity,
               "pack_unit": pack_unit}
    # This is exactly the contract consumed by the existing receipt parser.
    _trusted({product_code: product})
    return product


async def async_confirm_package(preference_store, product_code: str, variant_id: str,
                                pack_quantity: int, pack_unit: str, *,
                                confirmed: bool) -> bool:
    """Persist a user-verified mapping in one private atomic HA Store snapshot.

    A mismatched mapping cannot be overwritten: it requires an explicit revoke
    before re-confirming. Unrelated receipt history and preferences stay intact.
    """
    product = validate_confirmation(product_code, variant_id, pack_quantity,
                                    pack_unit, confirmed=confirmed)
    async with preference_store.lock:
        state = preference_store.data
        existing = _read_confirmed(state)
        previous = existing.get(product_code)
        if previous == product:
            return False
        if previous is not None:
            raise ValueError("Bereits bestätigt: zuerst diese EAN widerrufen")
        if len(existing) >= MAX_ITEMS:
            raise ValueError("Maximalzahl bestätigter Packungen erreicht")
        candidate = {**state, TRUSTED_PRODUCTS: {**existing, product_code: product}}
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return True


async def async_revoke_package(preference_store, product_code: str) -> bool:
    """Revoke only a confirmation; retain historical prices and receipt keys."""
    if not _valid_ean(product_code):
        raise ValueError("Ungültige EAN")
    async with preference_store.lock:
        state = preference_store.data
        existing = _read_confirmed(state)
        if product_code not in existing:
            return False
        updated = {code: product for code, product in existing.items()
                   if code != product_code}
        candidate = {**state, TRUSTED_PRODUCTS: updated}
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return True
