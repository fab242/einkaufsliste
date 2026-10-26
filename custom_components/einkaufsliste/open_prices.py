"""Optional crowdsourced grocery-price lookup from Open Prices (not live shop prices).

Only barcode-linked exact variants are queried. A returned location brand and
country must match the selected retailer; unproven entries are discarded.
Open Prices observations are day-granular and may differ from today's shelf price.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from .shopping_planner import Offer

OPEN_PRICES = "https://prices.openfoodfacts.org/api/v1/prices"
BRANDS = {"aldi": {"aldi", "aldi süd", "aldi nord", "aldi sud"},
          "kaufland": {"kaufland"}, "dm": {"dm", "dm-drogerie markt"},
          "nahkauf": {"nahkauf"}}


def valid_ean(code: str) -> bool:
    if not isinstance(code, str) or not code.isdigit() or len(code) not in (8, 13):
        return False
    digits = [int(n) for n in code]
    weights = [3 if (len(code) - 2 - i) % 2 == 0 else 1
               for i in range(len(code) - 1)]
    return (10 - sum(n * w for n, w in zip(digits[:-1], weights)) % 10) % 10 == digits[-1]


def parse_open_prices(data: dict, *, barcode: str, variant_id: str,
                      markets: tuple[str, ...], today=None,
                      *, max_age_days: int = 1,
                      regular_only: bool = False) -> list[Offer]:
    if not valid_ean(barcode) or not isinstance(data, dict):
        return []
    today = today or datetime.now(timezone.utc).date()
    result = []
    for row in data.get("items", [])[:100]:
        try:
            if row.get("product_code") != barcode or row.get("currency") != "EUR":
                continue
            if row.get("type") != "PRODUCT" or row.get("duplicate_of"):
                continue
            # Only an explicit non-discount flag proves an ordinary observed price.
            if regular_only and row.get("price_is_discounted") is not False:
                continue
            if not row.get("proof_id") or not row.get("location_id"):
                continue
            location = row.get("location") or {}
            if str(location.get("osm_address_country_code", "")).lower() != "de":
                continue
            brand = str(location.get("osm_brand") or location.get("osm_name") or "").strip().casefold()
            market = next((m for m in markets if brand in BRANDS[m]), None)
            if market is None:
                continue
            observed_date = datetime.strptime(row["date"], "%Y-%m-%d").date()
            if not timedelta(days=0) <= today - observed_date <= timedelta(days=max_age_days):
                continue
            product = row.get("product") or {}
            quantity = Decimal(str(product["product_quantity"]))
            unit = str(product["product_quantity_unit"]).lower()
            if unit in ("kg", "l"):
                quantity *= 1000
                unit = "g" if unit == "kg" else "ml"
            if unit not in ("g", "ml", "stück", "unit") or quantity <= 0:
                continue
            if unit == "unit":
                unit = "stück"
            price = Decimal(str(row["price"]))
            if not price.is_finite() or price < 0:
                continue
            # Date only: midnight is a conservative bound, not a fabricated exact time.
            observed_at = datetime.combine(observed_date, datetime.min.time(), timezone.utc)
            result.append(Offer(
                market, variant_id, product.get("product_name") or barcode,
                price, quantity, unit, observed_at,
                f"https://prices.openfoodfacts.org/prices/{int(row['id'])}"
            ))
        except (KeyError, ValueError, TypeError, InvalidOperation, OverflowError):
            continue
    return result


async def fetch_open_prices(session, *, barcode: str, variant_id: str,
                            markets: tuple[str, ...], max_age_days: int = 1,
                            regular_only: bool = False):
    if not valid_ean(barcode):
        return []
    params = {"product_code": barcode, "currency": "EUR", "size": 100}
    if regular_only:
        params["price_is_discounted"] = "false"
    async with session.get(OPEN_PRICES, params=params,
                           timeout=15, allow_redirects=False) as response:
        response.raise_for_status()
        payload = await response.json(content_type="application/json")
    return parse_open_prices(payload, barcode=barcode, variant_id=variant_id,
                             markets=markets, max_age_days=max_age_days,
                             regular_only=regular_only)
