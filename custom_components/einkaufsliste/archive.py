"""Archive of printed shopping lists for the Einkauf-Flex card.

When the card prints the shopping list, the printed items are moved here
(private HA ``Store``, key ``archive``) so every device sees the same archive.

* Newest list first; at most ``MAX_LISTS`` lists. Adding one more drops the
  oldest list.
* Each list keeps only what was printed: item name and the free-text quantity
  (the todo description). No prices, categories or personal data.
* The card removes the items from the shopping list only *after* the archive
  was saved, so a failed save never loses an item.
"""
from __future__ import annotations

import secrets
import unicodedata
from datetime import datetime, timezone

KEY = "archive"
MAX_LISTS = 10
MAX_ITEMS = 300
MAX_NAME = 160
MAX_QTY = 40


def _text(value: object, limit: int, label: str, *, allow_empty: bool = False) -> str:
    if value is None and allow_empty:
        return ""
    if type(value) is not str:
        raise ValueError(f"{label} muss Text sein")
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if not text and not allow_empty:
        raise ValueError(f"{label} darf nicht leer sein")
    if len(text) > limit:
        raise ValueError(f"{label} höchstens {limit} Zeichen")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError(f"{label} enthält ungültige Zeichen")
    return text


def normalize_items(raw: object) -> list[dict]:
    """Validate printed items; raises ``ValueError`` with a German message."""
    if type(raw) is not list or not raw:
        raise ValueError("Mindestens ein Artikel erforderlich")
    if len(raw) > MAX_ITEMS:
        raise ValueError(f"Höchstens {MAX_ITEMS} Artikel")
    out: list[dict] = []
    for row in raw:
        if type(row) is not dict:
            raise ValueError("Ungültiger Artikeleintrag")
        extra = set(row) - {"name", "qty"}
        if extra:
            raise ValueError("Unbekannte Felder: " + ", ".join(sorted(map(str, extra))))
        item = {"name": _text(row.get("name"), MAX_NAME, "Artikelname")}
        qty = _text(row.get("qty"), MAX_QTY, "Menge", allow_empty=True)
        if qty:
            item["qty"] = qty
        out.append(item)
    return out


def _valid_list(row: object) -> dict | None:
    if type(row) is not dict:
        return None
    try:
        created = datetime.fromisoformat(str(row.get("created")))
        items = normalize_items(row.get("items"))
    except (TypeError, ValueError):
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    ident = row.get("id")
    if type(ident) is not str or not ident.isalnum() or len(ident) > 32:
        return None
    return {"id": ident, "created": created.astimezone(timezone.utc).isoformat(),
            "items": items}


def get_archive(state: object) -> list[dict]:
    """Stored lists, newest first; invalid entries are skipped."""
    stored = state.get(KEY) if type(state) is dict else None
    if type(stored) is not list:
        return []
    rows = [r for r in (_valid_list(x) for x in stored) if r is not None]
    rows.sort(key=lambda r: r["created"], reverse=True)
    return rows[:MAX_LISTS]


async def async_add_list(preference_store, raw: object, now: datetime | None = None) -> dict:
    """Prepend one printed list; keep at most MAX_LISTS (oldest dropped).

    Memory changes only after the save succeeded.
    """
    items = normalize_items(raw)
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    new = {"id": secrets.token_hex(6), "created": stamp.isoformat(), "items": items}
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Ungültiger lokaler Datenspeicher")
        lists = [new] + get_archive(state)
        lists.sort(key=lambda r: r["created"], reverse=True)
        kept = lists[:MAX_LISTS]
        candidate = dict(state)
        candidate[KEY] = kept
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
    return {"id": new["id"], "lists": kept, "count": len(kept),
            "dropped": len(lists) - len(kept)}
