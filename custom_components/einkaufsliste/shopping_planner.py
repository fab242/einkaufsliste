"""Marktauswahl und sicherer Preisvergleich für eindeutig erkannte Varianten.

Die Preisangebote kommen von separaten, künftig anzubindenden Händlermodulen.
Nicht verfügbare oder veraltete Angebote werden nicht als aktuell ausgegeben.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable

from .product_catalog import ProductCatalog, DEFAULT_CATALOG

MARKETS = frozenset({"dm", "kaufland", "aldi", "nahkauf"})


def choose_markets(markets: Iterable[str]) -> tuple[str, ...]:
    selected = tuple(m.lower().strip() for m in markets)
    if not 1 <= len(selected) <= 2 or len(set(selected)) != len(selected):
        raise ValueError("Genau ein oder zwei unterschiedliche Märkte auswählen")
    if not set(selected) <= MARKETS:
        raise ValueError("Unbekannter Markt")
    return selected


@dataclass(frozen=True)
class Offer:
    market: str
    variant_id: str
    article_name: str
    price_eur: Decimal
    quantity: Decimal
    unit: str
    observed_at: datetime
    source: str

    def __post_init__(self):
        if self.market not in MARKETS:
            raise ValueError("Unbekannter Markt")
        if not self.variant_id or not self.article_name or not self.source:
            raise ValueError("Unvollständiges Angebot")
        if not self.price_eur.is_finite() or self.price_eur < 0:
            raise ValueError("Ungültiger Preis")
        if not self.quantity.is_finite() or self.quantity <= 0:
            raise ValueError("Ungültige Packungsgröße")
        if self.unit not in {"g", "ml", "stück"}:
            raise ValueError("Nicht unterstützte Einheit")
        if self.observed_at.tzinfo is None:
            raise ValueError("Zeitpunkt benötigt Zeitzone")


def choose_offer(
    text: str,
    offers: Iterable[Offer],
    markets: Iterable[str],
    *,
    preferred_id: str | None = None,
    catalog: ProductCatalog = DEFAULT_CATALOG,
    now: datetime | None = None,
    max_age: timedelta = timedelta(hours=12),
) -> dict:
    """Nur bestätigte Variante und vergleichbare, frische Angebote vergleichen.

    Angebote werden durch geprüfte externe Adapter mit korrekter Varianten-ID
    geliefert. Dies ist KEIN unsicherer Freitext-Produktmatcher.
    """
    selected = choose_markets(markets)
    match = catalog.identify(text, preferred_id)
    if match.status != "matched":
        return {"status": match.status, "candidates": [v.id for v in match.candidates]}
    variant = match.candidates[0]
    now = now or datetime.now(timezone.utc)
    valid = [o for o in offers if o.variant_id == variant.id
             and o.market in selected and timedelta(0) <= now - o.observed_at <= max_age]
    if not valid:
        return {"status": "no_price", "variant_id": variant.id}
    # Verschiedene Einheiten nie vermischen. Pro Einheit separat gruppieren.
    units = {o.unit for o in valid}
    if len(units) != 1:
        return {"status": "incomparable", "variant_id": variant.id}
    best = min(valid, key=lambda o: (o.price_eur / o.quantity, o.price_eur))
    return {
        "status": "priced",
        "variant_id": variant.id,
        "market": best.market,
        "article_name": best.article_name,
        "price_eur": str(best.price_eur),
        "quantity": str(best.quantity),
        "unit": best.unit,
        "price_per_unit": str(best.price_eur / best.quantity),
        "observed_at": best.observed_at.isoformat(),
        "source": best.source,
    }
