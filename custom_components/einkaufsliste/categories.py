"""Editable favourite categories of the Einkauf-Flex card.

The categories live in the private HA ``Store`` (key ``categories``) so they
are identical on every device. Favourites keep storing only the category *name*
in the description of their todo item; nothing in the shopping list, the
favourites or any price data is touched here.

* ``Sonstiges`` is the reserved fallback: it always exists and is always last.
* ``aliases`` hold former names after a rename. The card maps a favourite whose
  stored name is an alias to the renamed category, so a rename can never orphan
  a favourite even if the card could not rewrite every todo item.
* Without stored data the eight built-in categories apply (no migration).
"""
from __future__ import annotations

import re
import unicodedata

KEY = "categories"
FALLBACK = "Sonstiges"
FALLBACK_ICON = "mdi:dots-horizontal-circle-outline"
DEFAULT_ICON = "mdi:tag-outline"
MAX_CATEGORIES = 30
MAX_NAME = 40
MAX_ALIASES = 5
_ICON = re.compile(r"^mdi:[a-z0-9]+(?:-[a-z0-9]+)*$")

DEFAULT_CATEGORIES = (
    {"name": "Obst & Gemüse", "icon": "mdi:food-apple-outline"},
    {"name": "Backwaren", "icon": "mdi:baguette"},
    {"name": "Milch, Käse & Eier", "icon": "mdi:cheese"},
    {"name": "Fleisch & Fisch", "icon": "mdi:food-drumstick-outline"},
    {"name": "Vorrat", "icon": "mdi:pasta"},
    {"name": "Getränke", "icon": "mdi:bottle-soda-outline"},
    {"name": "Drogerie & Haushalt", "icon": "mdi:spray-bottle"},
    {"name": FALLBACK, "icon": FALLBACK_ICON},
)


def _name(value: object) -> str:
    """Validated, whitespace-collapsed category name."""
    if type(value) is not str:
        raise ValueError("Kategoriename muss Text sein")
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if not text:
        raise ValueError("Kategoriename darf nicht leer sein")
    if len(text) > MAX_NAME:
        raise ValueError(f"Kategoriename höchstens {MAX_NAME} Zeichen")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError("Kategoriename enthält ungültige Zeichen")
    return text


def _icon(value: object) -> str:
    if value is None or value == "":
        return DEFAULT_ICON
    if type(value) is not str or len(value) > 64 or not _ICON.fullmatch(value.strip().lower()):
        raise ValueError("Symbol muss ein mdi:-Symbol sein, z. B. mdi:cheese")
    return value.strip().lower()


def normalize_categories(raw: object) -> list[dict]:
    """Validate user input; return the canonical list (Sonstiges last).

    Raises ``ValueError`` with a German message; never mutates ``raw``.
    """
    if type(raw) is not list or not raw:
        raise ValueError("Mindestens eine Kategorie erforderlich")
    if len(raw) > MAX_CATEGORIES:
        raise ValueError(f"Höchstens {MAX_CATEGORIES} Kategorien")
    out: list[dict] = []
    seen: set[str] = set()
    fallback = None
    for row in raw:
        if type(row) is not dict:
            raise ValueError("Ungültiger Kategorieeintrag")
        extra = set(row) - {"name", "icon", "aliases"}
        if extra:
            raise ValueError("Unbekannte Felder: " + ", ".join(sorted(map(str, extra))))
        name = _name(row.get("name"))
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Kategorie „{name}“ ist doppelt")
        seen.add(key)
        item = {"name": name, "icon": _icon(row.get("icon")), "aliases": []}
        raw_aliases = row.get("aliases", [])
        if type(raw_aliases) is not list or len(raw_aliases) > MAX_ALIASES * 4:
            raise ValueError("Ungültige Alias-Liste")
        item["aliases"] = [_name(a) for a in raw_aliases]
        if key == FALLBACK.casefold():
            item["name"] = FALLBACK
            fallback = item
        else:
            out.append(item)
    if fallback is None:
        fallback = {"name": FALLBACK, "icon": FALLBACK_ICON, "aliases": []}
    out.append(fallback)
    # An alias never shadows a real name and is owned by exactly one category.
    owned = set(seen) | {FALLBACK.casefold()}
    for item in out:
        keep: list[str] = []
        for alias in item["aliases"]:
            k = alias.casefold()
            if k in owned:
                continue
            owned.add(k)
            keep.append(alias)
        item["aliases"] = keep[:MAX_ALIASES]
        if not item["aliases"]:
            del item["aliases"]
    return out


def get_categories(state: object) -> list[dict]:
    """Stored categories, or the built-in defaults when absent or invalid."""
    stored = state.get(KEY) if type(state) is dict else None
    if stored is not None:
        try:
            return normalize_categories(stored)
        except ValueError:
            pass
    return [dict(row) for row in DEFAULT_CATEGORIES]


async def async_save_categories(preference_store, raw: object) -> dict:
    """Atomically replace the category list; memory changes only after the save."""
    categories = normalize_categories(raw)
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Ungültiger lokaler Datenspeicher")
        candidate = dict(state)
        candidate[KEY] = categories
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
    return {"categories": categories, "count": len(categories)}
