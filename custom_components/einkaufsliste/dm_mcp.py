"""Strict dm MCP product-price adapter; exact GTIN required.

MCP responses may change: unsupported formats are ignored instead of guessing.
dm's searchProducts tool exposes online catalogue prices, not guaranteed
local branch shelf prices. No shopping-list text is sent to dm.
"""
import json
from datetime import datetime, timezone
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


def parse_dm_mcp(message: dict, *, gtin: str, variant_id: str, now=None) -> list[Offer]:
    """Only prices of a product with exactly matching GTIN; no fuzzy matching."""
    if not valid_ean(gtin):
        return []
    payload = _extract_payload(message)
    if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
        payload = payload["result"]
    if isinstance(payload, list):
        products = payload
    elif isinstance(payload, dict):
        products = payload.get("products") or payload.get("items") or (
            [payload] if payload.get("gtin") or payload.get("GTIN") else [])
    else:
        return []
    if not isinstance(products, list):
        return []
    found = []
    for product in products[:15]:
        if not isinstance(product, dict):
            continue
        code = str(product.get("gtin", product.get("GTIN", "")))
        if code != gtin:
            continue
        link = product.get("appLink") or product.get("url") or ""
        parsed_link = urlsplit(str(link))
        if parsed_link.scheme != "https" or parsed_link.hostname not in {"www.dm.de", "dm.de"}:
            continue
        price = product.get("price")
        if isinstance(price, dict):
            price = price.get("value") or price.get("amount")
        try:
            amount = Decimal(str(price))
        except (TypeError, InvalidOperation, ValueError):
            continue
        if not amount.is_finite() or amount <= 0:
            continue
        label = product.get("title") or product.get("name") or ""
        if not isinstance(label, str) or not label.strip():
            continue
        found.append(Offer(
            "dm", variant_id, label, amount, Decimal("1"), "stück",
            now or datetime.now(timezone.utc), str(link)
        ))
    return found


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
                       "clientInfo": {"name": "einkaufsliste-ha", "version": "0.2.0"}}}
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


async def fetch_dm_mcp(session, *, gtin: str, variant_id: str):
    if not valid_ean(gtin):
        return []
    return parse_dm_mcp(await _query_dm_mcp(session, gtin),
                        gtin=gtin, variant_id=variant_id)


def parse_dm_products(message):
    """Display dm online prices only for unambiguous validated GTIN + dm URL."""
    payload = _extract_payload(message)
    if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
        payload = payload["result"]
    if isinstance(payload, list):
        products = payload
    elif isinstance(payload, dict):
        products = payload.get("products") or payload.get("items") or (
            [payload] if payload.get("gtin") or payload.get("GTIN") else [])
    else:
        return []
    if not isinstance(products, list):
        return []
    result, seen = [], set()
    for item in products[:15]:
        if not isinstance(item, dict):
            continue
        code = str(item.get("gtin", item.get("GTIN", "")))
        if not valid_ean(code) or code in seen:
            continue
        link = str(item.get("appLink") or item.get("url") or "")
        parsed = urlsplit(link)
        if parsed.scheme != "https" or parsed.hostname not in {"www.dm.de", "dm.de"}:
            continue
        title = item.get("title") or item.get("name")
        if not isinstance(title, str) or not title.strip() or len(title) > 160:
            continue
        value = item.get("price")
        if isinstance(value, dict):
            value = value.get("value") or value.get("amount")
        try:
            price = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            continue
        if not price.is_finite() or price <= 0 or price > 10000:
            continue
        result.append({
            "product_code": code,
            "article_name": title.strip(),
            "brand": str(item.get("brand") or "")[:120],
            "quantity": str(item.get("quantity") or "")[:70],
            "price_eur": str(price),
            "product_source": "dm_mcp",
            "market": "dm",
            "market_availability": "unknown",
            "source_label": "dm Online-Katalog",
            "price_warning": "dm Onlinepreis, kein bestätigter Filialpreis",
            "source_url": link,
        })
        seen.add(code)
    return result


async def fetch_dm_products(session, query):
    """Search the official dm online catalogue on an explicit user query."""
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        return []
    return parse_dm_products(await _query_dm_mcp(session, query.strip()))
