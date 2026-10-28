"""Simple bon flow: assign parsed Kaufland bon lines to shopping-list names.

* Suggestions are only suggestions: the user reviews every row in the card.
* A price is stored per shopping-list name (``item_receipt_prices``) so it is
  shown even without an EAN. An optional, exact EAN additionally feeds the
  existing EAN receipt archive for cross-market comparison.
* No PDF bytes, no raw receipt text beyond single item names, no shopper data.
"""
from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from .open_prices import valid_ean
from .product_picker import selection_key
from .receipt_prices import append_receipts, validate_receipt_line
from .kaufland_pending_confirm import (
    TEXT_EAN, TEXT_ITEM, MAX_TEXT_EAN, _HASH, _MAX_HASHES,
    read_text_ean, read_text_item, receipt_text_key,
)

ITEM_PRICES = "item_receipt_prices"
MAX_PER_ITEM = 20
MAX_ITEMS = 500
MAX_NAMES = 300
MIN_SCORE = 0.6
_UNITS = frozenset({"l", "ml", "cl", "g", "kg", "st", "stk", "stck", "x", "pck", "pk"})
_TRANSLIT = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def tokens(text: object) -> list[str]:
    """Normalised word tokens without amounts/units (bon and list names alike)."""
    if not isinstance(text, str):
        return []
    text = unicodedata.normalize("NFKC", text).casefold().translate(_TRANSLIT)
    out = []
    for tok in re.findall(r"[a-z0-9]+", text):
        if len(tok) < 2 or tok.isdigit() or tok in _UNITS:
            continue
        if re.fullmatch(r"\d+[a-z]{1,3}", tok):  # 5l, 500g, 6x
            continue
        out.append(tok)
    return out


def _token_score(item_tok: str, bon_tok: str) -> float:
    if item_tok == bon_tok:
        return 1.0
    # Kaufland abbreviates: "MINERALW." for Mineralwasser.
    if len(bon_tok) >= 4 and item_tok.startswith(bon_tok):
        return 0.9 if len(bon_tok) / len(item_tok) >= 0.4 else 0.7
    # German compounds keep the head noun last: VOLLMILCH ~ Milch.
    if len(item_tok) >= 4 and bon_tok.endswith(item_tok):
        return 0.85
    if len(bon_tok) >= 4 and item_tok.endswith(bon_tok):
        return 0.8
    # Prefix/infix (MILCHREIS vs Milch) is weak evidence only.
    if len(item_tok) >= 4 and item_tok in bon_tok:
        return 0.45
    return 0.0


def similarity(item_name: object, bon_text: object) -> float:
    """0..1 score how well a shopping-list name describes a bon line."""
    item = tokens(item_name)
    bon = tokens(bon_text)
    if not item or not bon:
        return 0.0
    # Also allow "MINERAL WASSER" to match "Mineralwasser".
    bon = bon + [a + b for a, b in zip(bon, bon[1:])]
    return sum(max(_token_score(t, b) for b in bon) for t in item) / len(item)


def _price_ok(item: dict, price: Decimal, manual: bool) -> bool:
    try:
        gross = Decimal(str(item.get("unit_eur")))
    except (InvalidOperation, ValueError, TypeError):
        return False
    if price <= 0 or price > gross:
        return False
    return manual or price == gross


def suggest(pending: dict, names: list, state: dict) -> list[dict]:
    """One suggestion per given name, each bon line used at most once.

    Order of evidence: remembered bon-text->name, remembered/known EAN link,
    text similarity. Returns ``index`` None when nothing fits.
    """
    if type(pending) is not dict or type(pending.get("items")) is not list:
        raise ValueError("Bon ist nicht mehr in der Vorschau vorhanden")
    if type(names) is not list or len(names) > MAX_NAMES:
        raise ValueError("Ungültige Namensliste")
    clean, seen = [], set()
    for name in names:
        if isinstance(name, str) and name.strip() and len(name) <= 160:
            key = selection_key(name)
            if key and key not in seen:
                seen.add(key)
                clean.append(name.strip())
    items = pending["items"]
    text_item = read_text_item(state)
    text_ean = read_text_ean(state)
    selections = state.get("item_selections", {}) if type(state) is dict else {}
    if type(selections) is not dict:
        selections = {}
    eligible = [i for i, it in enumerate(items) if type(it) is dict and it.get("eligible")]
    candidates = []  # (score, rank, name_idx, bon_idx, source)
    for n_idx, name in enumerate(clean):
        key = selection_key(name)
        sel = selections.get(key) if type(selections.get(key)) is dict else {}
        for b_idx in eligible:
            bon = items[b_idx]
            bkey = receipt_text_key(bon.get("name"))
            if bkey and selection_key(text_item.get(bkey, "")) == key:
                candidates.append((1.0, 0, n_idx, b_idx, "remembered"))
                continue
            code = bon.get("product_code") or (text_ean.get(bkey) if bkey else None)
            if code and sel.get("product_code") == code:
                candidates.append((1.0, 1, n_idx, b_idx, "ean"))
                continue
            score = similarity(name, bon.get("name"))
            if score >= MIN_SCORE:
                candidates.append((round(score, 3), 2, n_idx, b_idx, "similar"))
    candidates.sort(key=lambda c: (-c[0], c[1], c[2], c[3]))
    by_name, used = {}, set()
    for score, _rank, n_idx, b_idx, source in candidates:
        if n_idx in by_name or b_idx in used:
            continue
        by_name[n_idx] = (b_idx, score, source)
        used.add(b_idx)
    out = []
    for n_idx, name in enumerate(clean):
        key = selection_key(name)
        sel = selections.get(key) if type(selections.get(key)) is dict else {}
        hit = by_name.get(n_idx)
        index, score, source = hit if hit else (None, 0.0, None)
        ean, ean_source = None, None
        if index is not None:
            bon = items[index]
            bkey = receipt_text_key(bon.get("name"))
            if bon.get("product_code"):
                ean, ean_source = bon["product_code"], "bon"
            elif bkey and text_ean.get(bkey):
                ean, ean_source = text_ean[bkey], "remembered"
        if not ean and valid_ean(sel.get("product_code")):
            ean, ean_source = sel["product_code"], "item"
        out.append({"name": name, "index": index, "score": score,
                    "source": source, "product_code": ean, "ean_source": ean_source})
    return out


def match_scan(pending: dict, ean: str, names: list, state: dict,
               product_name: str | None = None) -> dict:
    """Find bon line and list name for one scanned EAN (no write)."""
    if not valid_ean(ean):
        raise ValueError("Ungültige EAN")
    items = pending.get("items", []) if type(pending) is dict else []
    text_ean = read_text_ean(state)
    text_item = read_text_item(state)
    selections = state.get("item_selections", {}) if type(state) is dict else {}
    if type(selections) is not dict:
        selections = {}
    eligible = [i for i, it in enumerate(items) if type(it) is dict and it.get("eligible")]
    index, source = None, None
    for i in eligible:
        bkey = receipt_text_key(items[i].get("name"))
        if items[i].get("product_code") == ean or (bkey and text_ean.get(bkey) == ean):
            index, source = i, "ean"
            break
    clean = [n.strip() for n in names if isinstance(n, str) and n.strip()][:MAX_NAMES] \
        if type(names) is list else []
    if index is None and product_name:
        def both(a, b):
            return max(similarity(a, b), similarity(b, a))
        scored = sorted(((both(product_name, items[i].get("name")), i) for i in eligible),
                        reverse=True)
        if scored and scored[0][0] >= MIN_SCORE:
            index, source = scored[0][1], "product_name"
        else:
            # Catalogue names are long ("Haltbare Milch 3,5 %"): go via the list
            # name that describes the product and the bon line that name fits.
            named = max(((similarity(n, product_name), n) for n in clean), default=(0, None))
            if named[0] >= MIN_SCORE:
                via = max(((similarity(named[1], items[i].get("name")), i) for i in eligible),
                          default=(0, None))
                if via[0] >= MIN_SCORE:
                    index, source = via[1], "product_name"
    by_key = {selection_key(n): n for n in clean}
    name = None
    for key, sel in selections.items():
        if type(sel) is dict and sel.get("product_code") == ean and key in by_key:
            name = by_key[key]
            break
    if name is None and index is not None:
        bkey = receipt_text_key(items[index].get("name"))
        remembered = text_item.get(bkey) if bkey else None
        if remembered and selection_key(remembered) in by_key:
            name = by_key[selection_key(remembered)]
    if name is None:
        probes = [p for p in (items[index].get("name") if index is not None else None,
                              product_name) if p]
        best = max(((similarity(n, p), n) for n in clean for p in probes), default=(0, None))
        if best[0] >= MIN_SCORE:
            name = best[1]
    return {"index": index, "name": name, "source": source, "product_code": ean}


def _parse_assignments(pending: dict, assignments_json: str) -> list[dict]:
    if type(assignments_json) is not str or len(assignments_json) > 30000:
        raise ValueError("Zuordnungsdaten ungültig")
    try:
        rows = json.loads(assignments_json)
    except (TypeError, ValueError) as err:
        raise ValueError("Ungültiges Zuordnungs-JSON") from err
    if type(rows) is not list or not 1 <= len(rows) <= 75:
        raise ValueError("1 bis 75 Zuordnungen erforderlich")
    items = pending["items"]
    manual = bool(pending.get("manual_price_required"))
    seen_idx, seen_name, out = set(), set(), []
    for row in rows:
        if type(row) is not dict or set(row) - {"index", "name", "product_code", "price_eur"}:
            raise ValueError("Ungültige Zuordnung")
        index = row.get("index")
        if type(index) is not int or not 0 <= index < len(items) or index in seen_idx:
            raise ValueError("Ungültige oder doppelte Bon-Position")
        item = items[index]
        if not item.get("eligible"):
            raise ValueError("Pfand, Rückgabe oder Gewichtsware ohne Stückpreis")
        name = row.get("name")
        if type(name) is not str or not name.strip() or len(name) > 160:
            raise ValueError("Name des Eintrags fehlt")
        key = selection_key(name)
        if not key or key in seen_name:
            raise ValueError("Leerer oder doppelter Eintrag")
        code = row.get("product_code") or None
        if code is not None and not valid_ean(code):
            raise ValueError(f"EAN bei „{name.strip()}“ ist ungültig")
        if code and item.get("product_code") and item["product_code"] != code:
            raise ValueError(f"EAN bei „{name.strip()}“ weicht vom Bon ab")
        try:
            price = Decimal(str(row.get("price_eur", item.get("unit_eur"))).replace(",", "."))
        except (InvalidOperation, ValueError):
            raise ValueError(f"Preis bei „{name.strip()}“ ungültig") from None
        if not price.is_finite() or price != price.quantize(Decimal("0.01")) or \
                not _price_ok(item, price, manual):
            raise ValueError(f"Preis bei „{name.strip()}“ prüfen (höchstens Bonpreis)")
        seen_idx.add(index)
        seen_name.add(key)
        out.append({"index": index, "name": name.strip(), "key": key,
                    "product_code": code, "price": price,
                    "discounted": price != Decimal(str(item.get("unit_eur")))})
    return out


async def async_save(preference_store, pending: dict, fingerprint: str,
                     assignments_json: str) -> dict:
    """Atomically store item prices, optional EAN rows, memories and bon hash."""
    if type(fingerprint) is not str or _HASH.fullmatch(fingerprint) is None:
        raise ValueError("Ungültiger Bon-Fingerprint")
    if type(pending) is not dict or type(pending.get("items")) is not list:
        raise ValueError("Bon ist nicht mehr in der Vorschau vorhanden")
    async with preference_store.lock:
        state = preference_store.data
        if type(state) is not dict:
            raise ValueError("Ungültiger Store")
        hashes = state.get("kaufland_receipt_hashes", [])
        if type(hashes) is not list or len(hashes) >= _MAX_HASHES:
            raise ValueError("Ungültiges oder volles Bon-Dublettenregister")
        if fingerprint in hashes:
            raise ValueError("Bon wurde bereits übernommen")
        rows = _parse_assignments(pending, assignments_json)
        day = pending.get("bon_date")
        candidate = dict(state)
        ean_rows = [validate_receipt_line({
            "market": "kaufland", "product_code": r["product_code"],
            "purchased_on": day, "price_eur": format(r["price"], ".2f"),
            "discounted": r["discounted"]}) for r in rows if r["product_code"]]
        if ean_rows:
            append_receipts(candidate, ean_rows)
        prices = state.get(ITEM_PRICES, {})
        prices = {k: list(v) for k, v in prices.items() if type(v) is list} \
            if type(prices) is dict else {}
        text_ean, text_item = read_text_ean(state), read_text_item(state)
        selections = dict(state.get("item_selections", {})) \
            if type(state.get("item_selections")) is dict else {}
        for r in rows:
            bon_name = str(pending["items"][r["index"]].get("name", ""))[:100]
            entry = {"price_eur": format(r["price"], ".2f"), "purchased_on": day,
                     "market": "kaufland", "bon_text": bon_name,
                     "product_code": r["product_code"] or "",
                     "discounted": r["discounted"]}
            history = prices.pop(r["key"], [])
            prices[r["key"]] = [*history, entry][-MAX_PER_ITEM:]
            bkey = receipt_text_key(bon_name)
            if bkey:
                text_item.pop(bkey, None)
                text_item[bkey] = r["name"]
                if r["product_code"]:
                    text_ean.pop(bkey, None)
                    text_ean[bkey] = r["product_code"]
            if r["product_code"]:
                old = selections.get(r["key"])
                # Never overwrite a different product the user chose by hand.
                if type(old) is not dict or old.get("product_source") == "receipt" \
                        or old.get("product_code") == r["product_code"]:
                    selections[r["key"]] = {
                        "market": "kaufland", "article_no": "",
                        "product_code": r["product_code"],
                        "article_name": bon_name, "product_source": "receipt"}
        candidate[ITEM_PRICES] = dict(list(prices.items())[-MAX_ITEMS:])
        candidate[TEXT_ITEM] = dict(list(text_item.items())[-MAX_TEXT_EAN:])
        candidate[TEXT_EAN] = dict(list(text_ean.items())[-MAX_TEXT_EAN:])
        candidate["item_selections"] = selections
        candidate["kaufland_receipt_hashes"] = [*hashes, fingerprint]
        await preference_store.store.async_save(candidate)
        preference_store.data = candidate
        return {"saved": len(rows), "with_ean": len(ean_rows)}


def latest_item_price(state: dict, name: str) -> dict | None:
    """Labelled historical bon price for one shopping-list name."""
    prices = state.get(ITEM_PRICES, {}) if type(state) is dict else {}
    rows = prices.get(selection_key(name)) if type(prices) is dict else None
    if type(rows) is not list or not rows:
        return None
    row = max((r for r in rows if type(r) is dict and isinstance(r.get("purchased_on"), str)),
              key=lambda r: r["purchased_on"], default=None)
    if row is None:
        return None
    day = row["purchased_on"]
    warning = "Eigener Bonpreis vom " + day + " (historisch, kein heutiger Regalpreis)"
    if row.get("discounted"):
        warning += "; rabattierter Kauf"
    return {
        "status": "priced", "market": row.get("market", "kaufland"),
        "price_eur": row["price_eur"], "price_origin": "personal_receipt_history",
        "observed_date": day, "price_warning": warning,
        "receipt_discounted": bool(row.get("discounted")),
        "article_name": row.get("bon_text", ""),
        "quantity": "1", "unit": "stück",
    }
