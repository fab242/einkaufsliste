"""Explicit product and per-item market selections for the shopping card.

Selections are keyed by normalized shopping-list names and retained after
completing/removing list items. No similar product is silently selected.
"""
from datetime import datetime, timedelta
from .product_catalog import normalize
from .open_prices import valid_ean

MARKET_LABELS = {"kaufland": "Kaufland", "dm": "dm",
                 "aldi": "Aldi", "nahkauf": "nahkauf"}


def selection_key(name):
    if not isinstance(name, str):
        return ""
    return normalize(name)[:160]


def catalog_search(promotions, query, *, limit=35):
    """Return current, proven Kaufland deals, ranked by search term.

    Query is user-controlled. Substring matches rank ahead of token matches;
    an empty query never enumerates all products via HA state attributes.
    """
    q = selection_key(query)
    if len(q) < 2 or len(q) > 160:
        return []
    tokens = [t for t in q.split() if len(t) >= 2]
    ranked = []
    for item in promotions:
        title = normalize(item.article_name)
        score = (100 if q in title else 0) + sum(
            3 for t in tokens if t in title.split()
        ) + sum(1 for t in tokens if t in title)
        if not score:
            continue
        ranked.append((score, item))
    ranked.sort(key=lambda x: (-x[0], x[1].article_name, x[1].article_no))
    return [
        {
            "article_no": p.article_no, "article_name": p.article_name,
            "price_eur": str(p.price_eur), "unit": p.price_label,
            "valid_to": p.valid_to.isoformat(), "market": "kaufland",
        }
        for _, p in ranked[:limit]
    ]


def validate_selection(name, market, article_no, promotions, *, current_market):
    """Validate a manual choice before saving: never guess article identity."""
    key = selection_key(name)
    if not key or len(key) > 160:
        raise ValueError("Produktname fehlt")
    if market not in MARKET_LABELS:
        raise ValueError("Unbekannter Markt")
    if market != current_market:
        # Future stores can be remembered now, but cannot have an unverified ID.
        if article_no:
            raise ValueError("Artikelnummer nur für aktuell verbundene Quelle")
        return {"market": market, "article_no": ""}
    if not article_no:
        return {"market": market, "article_no": ""}
    matches = [p for p in promotions if p.article_no == article_no]
    if len(matches) != 1:
        raise ValueError("Artikelnummer nicht eindeutig in aktuellen Angeboten")
    promotion = matches[0]
    # Pin the *identity* of the article selected by the shopper.
    # A later reuse of the same store number for another size/product
    # must never inherit this confirmation automatically.
    return {
        "market": market, "article_no": article_no,
        "article_name": promotion.article_name,
        "quantity": str(promotion.quantity),
        "unit": promotion.unit,
        "price_label": promotion.price_label,
    }


def selection_matches_promotion(selection, promotion):
    """Ensure an exact previously selected product identity still matches.

    Legacy 0.4.0 selections have only article_name. Keep them persisted
    but require explicit re-selection before displaying another price.
    """
    return (
        isinstance(selection, dict)
        and selection.get("article_name") == promotion.article_name
        and selection.get("quantity") == str(promotion.quantity)
        and selection.get("unit") == promotion.unit
        and selection.get("price_label") == promotion.price_label
    )


def clear_selection(choices, name):
    """Remove one remembered per-item choice without touching other names."""
    key = selection_key(name)
    if not key:
        raise ValueError("Produktname fehlt")
    return choices.pop(key, None) is not None


def selected_price(selection, promotions, *, checked_at, now):
    """Only manually saved, unique and fresh promotion yields a price."""
    if not isinstance(selection, dict):
        return None
    if selection.get("market") != "kaufland":
        return None
    code = selection.get("article_no")
    if not isinstance(code, str) or not code or not checked_at:
        return None
    if not timedelta(0) <= now - checked_at < timedelta(hours=24):
        return None
    matches = [p for p in promotions if p.article_no == code]
    if len(matches) != 1:
        return None
    p = matches[0]
    if not selection_matches_promotion(selection, p):
        return None
    if not p.valid_from <= now.date() <= p.valid_to:
        return None
    return {
        "status": "priced", "market": "kaufland",
        "price_eur": str(p.price_eur), "article_name": p.article_name,
        "kaufland_article_no": code, "quantity": str(p.quantity),
        "unit": p.unit, "price_unit_label": p.price_label,
        "valid_to": p.valid_to.isoformat(),
        "price_origin": "parsebot_store_promotion",
        "price_warning": "Filialaktion via Parse.bot, kein garantierter Kassenpreis",
    }



def validate_catalog_selection(name, market, product_code, product_lookup):
    """Store only an exact EAN returned by a prior Open Food Facts search.

    The product identity is NOT proof of assortment, price, or store stock.
    """
    key = selection_key(name)
    if not key or len(key) > 160:
        raise ValueError("Produktname fehlt")
    if market not in MARKET_LABELS:
        raise ValueError("Unbekannter Markt")
    if not valid_ean(product_code):
        raise ValueError("Ungültige Produkt-EAN")
    product = product_lookup(product_code)
    if not isinstance(product, dict) or product.get("product_code") != product_code:
        raise ValueError("Produkt nicht in der aktuellen Suche bestätigt")
    source = product.get("product_source")
    if source not in {"open_food_facts", "dm_mcp"}:
        raise ValueError("Unbestätigte Produktquelle")
    if source == "dm_mcp" and market != "dm":
        raise ValueError("Offizielles dm-Produkt darf nur für dm gewählt werden")
    title = product.get("article_name")
    if not isinstance(title, str) or not title.strip() or len(title) > 160:
        raise ValueError("Ungültiger Produktname")
    return {
        "market": market,
        "article_no": "",
        "product_code": product_code,
        "article_name": title,
        "brand": str(product.get("brand") or "")[:120],
        "quantity_label": str(product.get("quantity") or "")[:70],
        "product_source": source,
    }
