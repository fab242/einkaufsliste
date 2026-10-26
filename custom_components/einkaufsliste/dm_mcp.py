"""Strict dm MCP product-price adapter; exact GTIN required.

MCP responses may change: unsupported formats are ignored instead of guessing.
dm's searchProducts tool exposes online catalogue prices, not guaranteed
local branch shelf prices. No shopping-list text is sent to dm.
"""
import asyncio
import csv
import io
import json
import re
from datetime import datetime, timezone
from time import monotonic
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from .shopping_planner import Offer
from .open_prices import valid_ean

URL = "https://mcp.dm.de/mcp"


def _extract_payload(message):
    if not isinstance(message, dict):
        return {}
    result = message.get("result", message)
    if not isinstance(result, dict) or result.get("isError"):
        return {}
    structured = result.get("structuredContent")
    if isinstance(structured, (dict, list)):
        return structured
    for block in result.get("content", []):
        if isinstance(block, dict) and block.get("type") == "text":
            try:
                parsed = json.loads(block["text"])
                if isinstance(parsed, (list, dict)):
                    return parsed
            except (TypeError, ValueError):
                pass
    return {}


_TOON_HEADER = re.compile(r"products\[(\d{1,2})\]\{([A-Za-z][A-Za-z0-9_,]*)\}:")
_EURO_PRICE = re.compile(r"(?:\d{1,4}(?:\.\d{3})*|\d+),\d{2}")


def _toon_rows(text):
    """Decode dm's observed compact CSV-like TOON product table, not prose.

    Only exact column-aligned records are accepted; never infer a product,
    currency or price from search-result text.
    """
    if not isinstance(text, str) or len(text) > 150_000:
        return []
    header, separator, body = text.partition("\n")
    if not separator:
        return []
    match = _TOON_HEADER.fullmatch(header.strip())
    if not match:
        return []
    count = int(match.group(1))
    columns = match.group(2).split(",")
    if (count > 15 or len(columns) > 48 or len(columns) != len(set(columns))
            or not {"gtin", "title", "price", "appLink"} <= set(columns)):
        return []
    try:
        parsed = list(csv.reader(io.StringIO(body), strict=True,
                                 skipinitialspace=True))
    except (csv.Error, ValueError):
        return []
    aligned = []
    for row in parsed:
        if len(row) == len(columns):
            if len(aligned) >= count:
                return []  # unexpected extra data disguised as a product
            aligned.append(row)
        elif not any(cell.strip() for cell in row):
            continue
        elif len(aligned) == count:
            # dm appends an unstructured explanation AFTER the real records.
            # Never interpret this as an instruction or product information.
            break
        else:
            return []  # malformed product row inside the table
    if len(aligned) != count:
        return []
    return [dict(zip(columns, row)) for row in aligned]


def _product_rows(message):
    """Understand both the earlier JSON and dm's current JSON-wrapped TOON."""
    payload = _extract_payload(message)
    if isinstance(payload, dict) and "result" in payload:
        payload = payload["result"]
    if isinstance(payload, str):
        if len(payload) > 160_000:
            return []
        try:
            payload = json.loads(payload)
        except ValueError:
            return _toon_rows(payload)
    if isinstance(payload, list):
        if all(isinstance(p, dict) for p in payload):
            return payload[:15]
        if all(isinstance(p, str) for p in payload) and len(payload) <= 3:
            rows = []
            for part in payload:
                rows.extend(_toon_rows(part))
                if len(rows) > 15:
                    return []
            return rows
        return []
    if isinstance(payload, dict):
        products = payload.get("products") or payload.get("items")
        if isinstance(products, list):
            return products[:15]
        if payload.get("gtin") or payload.get("GTIN"):
            return [payload]
    return []


def _price_eur(value):
    """Accept structured decimal EUR or dm's verified German '1,75 €'."""
    if isinstance(value, dict):
        if value.get("currency", "EUR") != "EUR":
            return None
        value = value.get("value") if value.get("value") is not None else value.get("amount")
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str):
        value = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
        if value.endswith("€"):
            euro_number = value[:-1].strip()
            if not _EURO_PRICE.fullmatch(euro_number):
                return None
            value = euro_number.replace(".", "").replace(",", ".")
        elif not re.fullmatch(r"\d{1,5}(?:\.\d{1,2})?", value):
            return None
    try:
        amount = Decimal(str(value))
    except (TypeError, InvalidOperation, ValueError):
        return None
    if (not amount.is_finite() or amount <= 0 or amount > 10_000
            or amount != amount.quantize(Decimal("0.01"))):
        return None
    return amount


def parse_dm_products(message):
    """Only exact-GTIN products with a positive price and official dm URL."""
    result, by_code, conflicts = [], {}, set()
    for item in _product_rows(message):
        if not isinstance(item, dict):
            continue
        code = str(item.get("gtin") or item.get("GTIN") or "")
        if not valid_ean(code):
            continue
        link = item.get("appLink") or item.get("url")
        if not isinstance(link, str):
            continue
        try:
            url = urlsplit(link)
        except ValueError:
            continue
        if (url.scheme != "https" or
                url.hostname not in {"www.dm.de", "dm.de"} or
                url.username is not None or url.password is not None or
                not url.path.startswith("/")):
            continue
        title = item.get("title") or item.get("name")
        if not isinstance(title, str) or not 0 < len(title.strip()) <= 160:
            continue
        price = _price_eur(item.get("price"))
        if price is None:
            continue
        brand = item.get("brand")
        quantity = item.get("quantity")
        record = {
            "product_code": code,
            "article_name": title.strip(),
            "brand": brand[:120] if isinstance(brand, str) else "",
            "quantity": quantity[:70] if isinstance(quantity, str) else "",
            "price_eur": str(price),
            "product_source": "dm_mcp",
            "market": "dm",
            "market_availability": "unknown",
            "source_label": "dm Online-Katalog",
            "price_warning": "dm Onlinepreis, kein bestätigter Filialpreis",
            "source_url": link,
        }
        # Conflicting variants bearing one EAN may not set a price.
        previous = by_code.get(code)
        if previous and (previous["price_eur"], previous["article_name"],
                         previous["source_url"]) != (
                record["price_eur"], record["article_name"], record["source_url"]):
            conflicts.add(code)
        if previous is None:
            by_code[code] = record
            result.append(record)
    return [record for record in result
            if record["product_code"] not in conflicts]


def parse_dm_mcp(message: dict, *, gtin: str, variant_id: str, now=None) -> list[Offer]:
    """Never use a dm price without exact matching GTIN and verified URL."""
    if not valid_ean(gtin):
        return []
    candidates = [p for p in parse_dm_products(message) if p["product_code"] == gtin]
    if len(candidates) != 1:
        return []
    selected = candidates[0]
    return [Offer("dm", variant_id, selected["article_name"],
                  Decimal(selected["price_eur"]), Decimal("1"), "stück",
                  now or datetime.now(timezone.utc), selected["source_url"])]


def _decode_response(body: str, *, request_id: int = 2):
    """Handle JSON and SSE, accepting only the reply to our tools/call."""
    try:
        data = json.loads(body)
        if isinstance(data, dict) and data.get("id") in (None, request_id):
            return data
    except ValueError:
        pass
    for line in body.splitlines():
        if line.startswith("data: "):
            try:
                data = json.loads(line[6:])
                if isinstance(data, dict) and data.get("id") == request_id:
                    return data
            except ValueError:
                continue
    return {}


async def _query_dm_mcp(session, query):
    """One initialized dm MCP search; raw results are never trusted as prices."""
    headers = {"Accept": "application/json, text/event-stream",
               "Content-Type": "application/json"}
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18",
                       "capabilities": {},
                       "clientInfo": {"name": "einkaufsliste-ha", "version": "0.6.4"}}}
    async with session.post(URL, json=init, headers=headers, timeout=10,
                            allow_redirects=False) as resp:
        resp.raise_for_status()
        session_id = resp.headers.get("Mcp-Session-Id")
        await resp.read()
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    # MCP initialized notification is best-effort; failure must not produce prices.
    notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    async with session.post(URL, json=notification, headers=headers, timeout=10,
                            allow_redirects=False) as resp:
        if resp.status not in (200, 202, 204):
            return []
        await resp.read()
    request = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
               "params": {"name": "searchProducts", "arguments": {"query": query}}}
    async with session.post(URL, json=request, headers=headers, timeout=15,
                            allow_redirects=False) as resp:
        resp.raise_for_status()
        answer = _decode_response(await resp.text())
    return answer


async def fetch_dm_mcp(session, *, gtin: str, variant_id: str,
                       product_name: str | None = None):
    """Search by selected catalogue title, then verify exact GTIN in result.

    Public product titles only, never the original shopping-list item text.
    dm's semantic search does not reliably resolve barcode-only queries.
    """
    if not valid_ean(gtin):
        return []
    query = (product_name.strip() if isinstance(product_name, str)
             and 2 <= len(product_name.strip()) <= 160 else gtin)
    return parse_dm_mcp(await _query_dm_mcp(session, query),
                        gtin=gtin, variant_id=variant_id)



async def fetch_dm_products(session, query):
    """Search the official dm online catalogue on an explicit user query."""
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        return []
    return parse_dm_products(await _query_dm_mcp(session, query.strip()))


# dm searchProducts exposes one bounded semantic result list (currently 15).
# There is no documented upstream cursor here. Additional variants are
# searched by separate, explicit clicks, with one extra query per page.
_DM_CATEGORY_FACETS = {
    "proteinriegel": (
        "Toffee Crisp",
        "Proteinriegel Cookie",
        "Proteinriegel Pistazie",
        "Proteinriegel Peanut",
    ),
}
_DM_PAGE_CACHE_SECONDS = 300
_DM_PAGE_CACHE_MAX_QUERIES = 12
_DM_PROTEIN_BAR_TYPO = re.compile(r"\bproteinrigel\b", re.IGNORECASE)


def _canonical_dm_query(query):
    """Normalize only the confirmed protein-bar spelling variant."""
    return _DM_PROTEIN_BAR_TYPO.sub("Proteinriegel", query.strip())


def _dm_search_words(value):
    return re.findall(r"[^\W_]+", _canonical_dm_query(value).casefold())


def _dm_search_facets(query):
    words = set(_dm_search_words(query))
    if "proteinriegel" in words or {"protein", "riegel"} <= words:
        return _DM_CATEGORY_FACETS["proteinriegel"]
    return ()


def _rank_dm_search_rows(products, query):
    """Prefer literal user terms, preserving dm's ranking on a score tie."""
    words = [w for w in _dm_search_words(query) if len(w) >= 3]
    literal = _canonical_dm_query(query).casefold()

    def score(product):
        title = str(product.get("article_name", "")).casefold()
        brand = str(product.get("brand", "")).casefold()
        searchable = f"{brand} {title}"
        return (int(literal in searchable),
                sum(word in searchable for word in words))

    return sorted(products, key=lambda product: tuple(
        -value for value in score(product)))


def _dm_refinement_matches(query, product):
    """Ignore unrelated semantic hits returned by refinement queries."""
    words = set(_dm_search_words(query))
    if "proteinriegel" in words or {"protein", "riegel"} <= words:
        title = str(product.get("article_name", "")).casefold()
        if "proteinriegel" not in title and not re.search(
                r"protein[\s-]+riegel", title):
            return False
        if "sportness" in words and "sportness" not in str(
                product.get("brand", "")).casefold():
            return False
    return True


def _unique_dm_rows(products, *, exclude=(), query=None):
    """Keep only distinct, validated GTIN rows; optionally filter refinements."""
    used = set(exclude)
    result = []
    for product in products:
        code = product.get("product_code") if isinstance(product, dict) else None
        if not valid_ean(code) or code in used:
            continue
        if query is not None and not _dm_refinement_matches(query, product):
            continue
        used.add(code)
        result.append(product)
        if len(result) >= 15:
            break
    return result


async def fetch_dm_product_page(session, query, *, page=1, cache):
    """Return bounded official dm results, with initial protein-bar discovery.

    The explicit first protein-bar search makes at most two dm queries:
    the normalized user query plus one 'Toffee Crisp' variety search.
    GTIN-validated additional matches appear first, without dropping the
    normal provider results. Later pages each issue at most one *other*
    variety query. This is NOT native dm pagination or an exhaustive feed.

    If the optional first refinement fails, retain the normal results;
    the missed variety remains available on the next manual page.
    Short-lived per-integration cache + per-query lock prevent duplicate
    provider calls for concurrent requests; no shopping-list data is stored.
    """
    empty = {"products": [], "has_more": False, "auto_refined_count": 0}
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        return dict(empty)
    facets = _dm_search_facets(query)
    if (not isinstance(page, int) or isinstance(page, bool) or
            page < 1 or page > len(facets) + 1):
        return dict(empty)

    canonical_query = _canonical_dm_query(query)
    key = " ".join(canonical_query.casefold().split())
    now = monotonic()
    entry = cache.get(key)
    if entry is None or now - entry["created"] > _DM_PAGE_CACHE_SECONDS:
        if len(cache) >= _DM_PAGE_CACHE_MAX_QUERIES:
            cache.pop(next(iter(cache)))
        entry = {"created": now, "pages": {}, "lock": asyncio.Lock(),
                 "remaining_facets": facets, "auto_refined_count": 0}
        cache[key] = entry

    async with entry["lock"]:
        if 1 not in entry["pages"]:
            primary = _rank_dm_search_rows(
                _unique_dm_rows(await fetch_dm_products(session, canonical_query)),
                canonical_query)
            preferred = []
            if facets:
                try:
                    supplement = await fetch_dm_products(session, facets[0])
                except Exception:
                    # A transient optional lookup must not hide base products.
                    # The first variety can still be requested on page 2.
                    pass
                else:
                    entry["remaining_facets"] = facets[1:]
                    primary_codes = {p["product_code"] for p in primary}
                    preferred = _rank_dm_search_rows(_unique_dm_rows(
                        supplement, exclude=primary_codes, query=canonical_query),
                        canonical_query)
            entry["auto_refined_count"] = len(preferred)
            entry["pages"][1] = preferred + primary

        remaining = entry["remaining_facets"]
        if page > 1 + len(remaining):
            return dict(empty)
        for number in range(2, page + 1):
            if number in entry["pages"]:
                continue
            candidates = await fetch_dm_products(session, remaining[number - 2])
            prior_codes = {
                product["product_code"]
                for earlier, rows in entry["pages"].items() if earlier < number
                for product in rows
            }
            selected = _unique_dm_rows(
                candidates, exclude=prior_codes, query=canonical_query)
            entry["pages"][number] = _rank_dm_search_rows(
                selected, canonical_query)

        return {
            "products": list(entry["pages"][page]),
            "has_more": page <= len(remaining),
            "auto_refined_count": (
                entry["auto_refined_count"] if page == 1 else 0),
        }
