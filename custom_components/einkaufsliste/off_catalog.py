"""Broad, *non-retailer-specific* food catalogue search with explicit throttling.

Open Food Facts contains community-maintained product identities, not a
Kaufland inventory and not shelf prices. Only an explicit search triggers
a network request. Cached results can be selected by exact EAN.
"""
import asyncio
from collections import OrderedDict

from .open_prices import valid_ean
from .product_catalog import normalize

SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"
PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
SEARCH_FIELDS = (
    "code,product_name,product_name_de,brands,quantity,"
    "categories_tags,categories,stores_tags"
)
USER_AGENT = "EinkaufslisteHA/0.5 (https://github.com/fab242/einkaufsliste)"
CACHE_SECONDS = 6 * 60 * 60
MIN_REQUEST_INTERVAL = 7.0     # <= 8.6 requests/minute per integration
MAX_CACHED_QUERIES = 50
MAX_RESULTS = 60
PAGE_SIZE = 80
MAX_PAGES = 25


def parse_catalog(payload, query, *, limit=MAX_RESULTS):
    """Keep exact, selectable barcodes; never attach prices or retail stock."""
    if not isinstance(payload, dict) or not isinstance(payload.get("products"), list):
        raise ValueError("Ungültige Open-Food-Facts-Suchantwort")
    q = normalize(query)
    terms = [t for t in q.split() if len(t) >= 2]
    if len(q) < 2 or not terms:
        return []
    results = {}
    for row in payload["products"][:120]:
        if not isinstance(row, dict):
            continue
        code = str(row.get("code", ""))
        if not valid_ean(code):
            continue
        name = row.get("product_name_de") or row.get("product_name")
        if not isinstance(name, str) or not name.strip():
            continue
        name = name.strip()[:160]
        brand = str(row.get("brands") or "").strip()[:120]
        quantity = str(row.get("quantity") or "").strip()[:70]
        categories = str(row.get("categories") or "").strip()[:200]
        category_tags = row.get("categories_tags") or []
        if not isinstance(category_tags, list):
            category_tags = []
        haystack = normalize(" ".join((
            name, brand, categories, " ".join(
                str(t).split(":")[-1] for t in category_tags[:25]))))
        # Don't silently suggest unrelated products returned by broad indexes.
        score = 100 if q in normalize(name) else 0
        score += 25 if q in normalize(brand) else 0
        score += 8 if q in normalize(categories) else 0
        score += sum(5 for t in terms if t in haystack)
        if score == 0:
            continue
        existing = results.get(code)
        if existing and existing[0] >= score:
            continue
        results[code] = (score, {
            "product_code": code,
            "article_name": name,
            "brand": brand,
            "quantity": quantity,
            "product_source": "open_food_facts",
            "source_label": "Open Food Facts",
            "price_eur": None,
            "market_availability": "unknown",
        })
    return [row for _, row in sorted(
        results.values(), key=lambda item: (
            -item[0], item[1]["article_name"].casefold(), item[1]["product_code"])
    )[:limit]]


class CatalogSearch:
    """Single-instance search throttle, bounded cache, and verified EAN lookup."""

    def __init__(self):
        self._cache = OrderedDict()
        self._by_code = {}
        self._last_request = None
        self._lock = asyncio.Lock()

    def selected_product(self, code):
        """Return metadata only if this catalogue supplied the exact EAN."""
        return self._by_code.get(code)

    async def search(self, session, query, *, page=1):
        q = normalize(query)
        if len(q) < 2 or len(q) > 160 or type(page) is not int or not 1 <= page <= MAX_PAGES:
            return {"products": [], "has_more": False}
        key = (q, page)
        loop = asyncio.get_running_loop()
        async with self._lock:
            now = loop.time()
            cached = self._cache.get(key)
            if cached and now - cached[0] < CACHE_SECONDS:
                self._cache.move_to_end(key)
                return {"products": [dict(p) for p in cached[1]["products"]],
                        "has_more": cached[1]["has_more"]}
            if self._last_request is not None:
                delay = MIN_REQUEST_INTERVAL - (now - self._last_request)
                if delay > 0:
                    await asyncio.sleep(delay)
            self._last_request = loop.time()
            try:
                async with session.get(
                    SEARCH_URL,
                    params={
                        "search_terms": query.strip(), "search_simple": 1,
                        "action": "process", "json": 1,
                        "fields": SEARCH_FIELDS, "page_size": PAGE_SIZE,
                        "page": page,
                        "lc": "de", "cc": "de",
                    },
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                    timeout=15,
                    allow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type="application/json")
                results = parse_catalog(payload, query)
                total = payload.get("count", 0)
                has_more = (type(total) is int and total > page * PAGE_SIZE
                            and page < MAX_PAGES)
                data = {"products": results, "has_more": has_more}
            except Exception as exc:
                raise LookupError("Open-Food-Facts-Suche derzeit nicht verfügbar") from exc
            self._cache[key] = (loop.time(), data)
            self._cache.move_to_end(key)
            while len(self._cache) > MAX_CACHED_QUERIES:
                self._cache.popitem(last=False)
            for item in results:
                self._by_code[item["product_code"]] = dict(item)
            if len(self._by_code) > 1000:
                # Drop old selection candidates but keep the current results.
                self._by_code = {
                    p["product_code"]: dict(p)
                    for _, rows in self._cache.values() for p in rows["products"]
                }
            return {"products": [dict(p) for p in results],
                    "has_more": has_more}

    async def lookup_code(self, session, code):
        """Name/brand for one explicitly scanned EAN; None if unknown or offline."""
        if not valid_ean(code):
            return None
        if code in self._by_code:
            return dict(self._by_code[code])
        loop = asyncio.get_running_loop()
        async with self._lock:
            if self._last_request is not None:
                delay = MIN_REQUEST_INTERVAL - (loop.time() - self._last_request)
                if delay > 0:
                    await asyncio.sleep(min(delay, MIN_REQUEST_INTERVAL))
            self._last_request = loop.time()
            try:
                async with session.get(
                    PRODUCT_URL.format(code=code),
                    params={"fields": "code,product_name,product_name_de,brands,quantity"},
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                    timeout=10, allow_redirects=False,
                ) as response:
                    if response.status != 200:
                        return None
                    payload = await response.json(content_type=None)
            except Exception:
                return None
        product = payload.get("product") if isinstance(payload, dict) else None
        if not isinstance(product, dict):
            return None
        name = product.get("product_name_de") or product.get("product_name")
        if not isinstance(name, str) or not name.strip():
            return None
        item = {
            "product_code": code, "article_name": name.strip()[:160],
            "brand": str(product.get("brands") or "").strip()[:120],
            "quantity": str(product.get("quantity") or "").strip()[:70],
            "product_source": "open_food_facts", "source_label": "Open Food Facts",
            "price_eur": None, "market_availability": "unknown",
        }
        if len(self._by_code) > 500:
            self._by_code.pop(next(iter(self._by_code)))
        self._by_code[code] = item
        return dict(item)
