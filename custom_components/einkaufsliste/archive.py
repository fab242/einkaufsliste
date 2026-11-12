"""Archive of printed shopping lists for the Einkauf-Flex card.

When the card prints the shopping list it stores the printed items here (key
``archive`` in the private HA ``Store``) and only then removes them from the
todo list. The archive keeps at most ``MAX_LISTS`` lists, newest first; adding
one more drops the oldest. Nothing else in the store is touched.

Each list: ``{"id": <hex>, "created": <ISO time with offset>, "items":
[{"summary": str, "description": str}]}``. ``description`` holds the quantity
text exactly like the todo item (empty = 1).
"""
from __future__ import annotations

import re
import secrets
import unicodedata
from datetime import datetime

KEY = "archive"
MAX_LISTS = 10
MAX_ITEMS = 300
MAX_SUMMARY = 160
MAX_DESCRIPTION = 200
_ID = re.compile(r"^[0-9a-f]{12,32}$")


def _text(value: object, limit: int, field: str, *, required: bool) -> str:
    if value is None:
        value = ""
    if type(value) is not str:
        raise ValueError(f"{field} muss Text sein")
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if required and not text:
        raise ValueError(f"{field} darf nicht leer sein")
    if len(text) > limit:
        raise ValueError(f"{field} höchstens {limit} Zeichen")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError(f"{field} enthält ungültige Zeichen")
    return text


def normalize_items(raw: object) -> list[dict]:
    """Validate the printed items; raises ``ValueError`` with a German message."""
    if type(raw) is not list or not raw:
        raise ValueError("Mindestens ein Artikel erforderlich")
    if len(raw) > MAX_ITEMS:
        raise ValueError(f"Höchstens {MAX_ITEMS} Artikel")
    out: list[dict] = []
    for row in raw:
        if type(row) is not dict:
            raise ValueError("Ungültiger Artikeleintrag")
        extra = set(row) - {"summary", "description"}
        if extra:
            raise ValueError("Unbekannte Felder: " + ", ".join(sorted(map(str, extra))))
        out.append({
            "summary": _text(row.get("summary"), MAX_SUMMARY, "Artikelname", required=True),
            "description": _text(row.get("description"), MAX_DESCRIPTION, "Menge", required=False),
        })
    return out


def _valid_list(row: object) -> dict | None:
    if type(row) is not dict or type(row.get("id")) is not str or not _ID.fullmatch(row["id"]):
        return None
    created = row.get("created")
    if type(created) is not str:
        return None
    try:
        datetime.fromisoformat(created)
        items = normalize_items(row.get("items"))
    except ValueError:
        return None
    return {"id": row["id"], "created": created, "items": items}


def get_archive(state: object) -> list[dict]:
    """Stored lists, newest first; invalid entries are skipped, never raised."""
    stored = state.get(KEY) if type(state) is dict else None
    if type(stored) is not list:
        return []
    rows = [r for r in (_valid_list(x) for x in stored) if r is not None]
    rows.sort(key=lambda r: datetime.fromisoformat(r["created"]), reverse=True)
    return rows[:MAX_LISTS]


async def async_archive_list(preference_store, raw_items: object, now: datetime) -> dict:
    """Prepend one printed list; drop the oldest beyond ``MAX_LISTS``.

    The in-memory state changes only after the save succeeded.
    """
    if now.tzinfo is None:
        raise ValueError("Zeitpunkt ohne Zeitzone")
    items = normalize_items(raw_items)
    entry = {"id": secrets.token_hex(8), "created": now.isoformat(timespec="seconds"), "items": items}
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Ungültiger lokaler Datenspeicher")
        lists = [entry] + get_archive(state)
        kept, dropped = lists[:MAX_LISTS], len(lists) - MAX_LISTS
        candidate = dict(state)
        candidate[KEY] = kept
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
    return {"id": entry["id"], "lists": kept, "count": len(kept), "dropped": max(0, dropped)}
