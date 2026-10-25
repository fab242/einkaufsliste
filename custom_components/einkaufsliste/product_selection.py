"""Persistent per-shopping-name choices and read-only, bounded offer search.

Product selections are **not** inferred from name similarity.  The shopper
explicitly confirms the article number from a current store-specific offer.
For other markets the shopper may save a market preference without inventing
a price until a price provider is added.
"""
from decimal import Decimal
from .product_catalog import normalize
from .kaufland_parsebot import SOURCE_URL

MARKET_NAMES = {"kaufland": "Kaufland", "dm": "dm",
                "aldi": "Aldi", "nahkauf": "nahkauf"}
MAX_RESULTS = 40
MAX_NAME_LENGTH = 120


def selection_key(product: str) -> str:
    """Canonical name shared by favorites and freely added shopping items."""
    if (not isinstance(product, str) or not product.strip()
            or len(product.strip()) > MAX_NAME_LENGTH
            or any(ord(ch) < 32 for ch in product)):
        raise ValueError("Ungültiger Einkaufsartikel")
    key = normalize(product)
    if not key:
        raise ValueError("Ungültiger Einkaufsartikel")
    return key


def unique_promotion(promotions, article_no):
    """Only a single, currently valid offer may supply a price."""
    if not isinstance(article_no, str):
        return None
    found = [p for p in promotions if p.article_no == article_no]
    return found[0] if len(found) == 1 else None


def search_offers(promotions, query: str, *, limit: int = MAX_RESULTS) -> list[dict]:
    """Local search in already fetched, date-checked Parse.bot promotions.

    This NEVER makes a network call or consumes additional API credits.
    Partial name matches are suggestions, not proof of product identity.
    """
    if not isinstance(query, str) or len(query) > MAX_NAME_LENGTH:
        return []
    needle = normalize(query)
    if len(needle) < 2:
        return []
    ranked = []
    seen = set()
    for p in promotions:
        hay = normalize(p.article_name)
        if needle not in hay or p.article_no in seen:
            continue
        # Multiple offers with the same number cannot be selected safely.
        if unique_promotion(promotions, p.article_no) is None:
            continue
        seen.add(p.article_no)
        relevance = 0 if hay.startswith(needle) else 1
        ranked.append((relevance, hay, p))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return [
        {
            "article_no": p.article_no,
            "article_name": p.article_name,
            "price_eur": str(p.price_eur),
            "price_label": p.price_label,
            "quantity": str(p.quantity),
            "unit": p.unit,
            "valid_to": p.valid_to.isoformat(),
            "market": "kaufland",
        }
        for _, _, p in ranked[:max(1, min(limit, MAX_RESULTS))]
    ]


def validate_selection(market: str, article_no: str, promotions) -> dict:
    """Validate a user's explicit selection before persisting it."""
    if market not in MARKET_NAMES or not isinstance(article_no, str):
        raise ValueError("Unbekannter Markt oder Artikel")
    if not article_no:
        return {"market": market, "article_no": ""}
    if market != "kaufland":
        raise ValueError("Für diesen Markt ist noch keine Artikelsuche angebunden")
    p = unique_promotion(promotions, article_no)
    if p is None:
        raise ValueError("Artikelnummer nicht eindeutig in gültigen Filialangeboten")
    return {
        "market": market,
        "article_no": p.article_no,
        "article_name": p.article_name,
        "quantity": str(p.quantity),
        "unit": p.unit,
        "price_label": p.price_label,
    }


def selected_price_line(selection: dict, promotions) -> dict:
    """Do not fall back to another store when the shopper chose a store."""
    if not isinstance(selection, dict):
        return {"status": "no_price", "price_reason": "invalid_selection"}
    market = selection.get("market")
    if market not in MARKET_NAMES:
        return {"status": "no_price", "price_reason": "invalid_selection"}
    number = selection.get("article_no", "")
    line = {
        "status": "no_price", "price_reason": "no_current_selected_offer",
        "selected_market": market,
        "selected_article_no": number,
        "selected_article_name": selection.get("article_name", ""),
    }
    if market != "kaufland":
        line["price_reason"] = "market_provider_not_configured"
        return line
    if not number:
        line["price_reason"] = "no_article_selected"
        return line
    promo = unique_promotion(promotions, number)
    if promo is None:
        # Keep the prior choice visible, but never retain an expired price.
        return line
    # Article numbers must not accidentally resolve to a different pack
    # after store assortments or promotional catalogue records change.
    if (selection.get("article_name") != promo.article_name
            or selection.get("quantity") != str(promo.quantity)
            or selection.get("unit") != promo.unit
            or selection.get("price_label") != promo.price_label):
        line["price_reason"] = "selected_article_changed"
        return line
    line.update({
        "status": "priced",
        "market": "kaufland",
        "article_name": promo.article_name,
        "price_eur": str(promo.price_eur),
        "quantity": str(promo.quantity),
        "unit": promo.unit,
        "price_per_unit": str(promo.price_eur / promo.quantity),
        "source": SOURCE_URL,
        "price_origin": "parsebot_store_promotion",
        "price_unit_label": promo.price_label,
        "valid_to": promo.valid_to.isoformat(),
        "kaufland_article_no": promo.article_no,
        "selected_article_name": promo.article_name,
        "price_warning": "Filialaktion laut Parse.bot, kein garantierter Kassenpreis",
    })
    return line
