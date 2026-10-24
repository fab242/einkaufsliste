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
    result = message.get("result", message) if isinstance(message, dict) else {}
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    for block in result.get("content", []):
        if isinstance(block, dict) and block.get("type") == "text":
            try:
                parsed = json.loads(block["text"])
                if isinstance(parsed, (list, dict)):
                    return parsed
            except (TypeError, ValueError):
                pass
    return {}


def parse_dm_mcp(message: dict, *, gtin: str, now=None) -> list[Offer]:
    """Only prices of a product with exactly matching GTIN; no fuzzy matching."""
    if not valid_ean(gtin):
        return []
    payload = _extract_payload(message)
    if isinstance(payload, list):
        products = payload
    elif isinstance(payload, dict):
        products = payload.get("products") or payload.get("items") or (
            [payload] if payload.get("gtin") else [])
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
            "dm", "", label, amount, Decimal("1"), "stück",
            now or datetime.now(timezone.utc), str(link)
        ))
    return found


def _decode_response(body: str):
    """Handle JSON responses and SSE data frames; ignore notifications."""
    try:
        data = json.loads(body)
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    for line in body.splitlines():
        if line.startswith("data: "):
            try:
                data = json.loads(line[6:])
                if isinstance(data, dict) and data.get("id") is not None:
                    return data
            except ValueError:
                continue
    return {}


async def fetch_dm_mcp(session, *, gtin: str, variant_id: str):
    if not valid_ean(gtin):
        return []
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
               "params": {"name": "searchProducts", "arguments": {"query": gtin}}}
    async with session.post(URL, json=request, headers=headers, timeout=15,
                            allow_redirects=False) as resp:
        resp.raise_for_status()
        answer = _decode_response(await resp.text())
    offers = parse_dm_mcp(answer, gtin=gtin)
    return [Offer(o.market, variant_id, o.article_name, o.price_eur, o.quantity,
                  o.unit, o.observed_at, o.source) for o in offers]
