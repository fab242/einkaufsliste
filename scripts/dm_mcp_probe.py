"""One-off sanitized read-only probe of the public dm MCP search tool.

No user search strings, credentials, purchase history, or personal data.
Remove the diagnostic job after inspecting the public server response.
"""
import json
import urllib.request
import urllib.error

ENDPOINT = "https://mcp.dm.de/mcp"
HEADERS = {"Accept": "application/json, text/event-stream",
           "Content-Type": "application/json"}


def rpc(message):
    request = urllib.request.Request(
        ENDPOINT, data=json.dumps(message).encode(), headers=HEADERS,
        method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
            session = response.headers.get("Mcp-Session-Id")
            data = response.read(100000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status, session, data = exc.code, None, exc.read(1200).decode("utf-8", "replace")
    print("HTTP", status, "method", message["method"], "content_size", len(data),
          "session_received", bool(session))
    if status >= 400:
        print("HTTP_ERROR_PUBLIC_PREFIX", repr(data[:240]))
        return {}, session, status
    try:
        payload = json.loads(data)
        return payload, session, status
    except (TypeError, ValueError):
        for line in data.splitlines():
            if line.startswith("data: "):
                try:
                    payload = json.loads(line[6:])
                    if payload.get("id") == message.get("id"):
                        return payload, session, status
                except ValueError:
                    continue
    return {}, session, status


init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18",
                   "capabilities": {},
                   "clientInfo": {"name": "einkaufsliste-diagnostics", "version": "0.6.0"}}}
hello, session, status = rpc(init)
print("INIT_KEYS", list(hello.get("result", {})))
if status != 200 or not hello.get("result"):
    raise SystemExit("Initialize rejected")

if session:
    HEADERS["Mcp-Session-Id"] = session
HEADERS["MCP-Protocol-Version"] = "2025-06-18"
rpc({"jsonrpc": "2.0", "method": "notifications/initialized"})
listing, _, _ = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
for tool in listing.get("result", {}).get("tools", []):
    if tool.get("name") == "searchProducts":
        print("SEARCH_SCHEMA_KEYS", sorted(tool.get("inputSchema", {}).get("properties", {}).keys()))
        print("SEARCH_REQUIRED", tool.get("inputSchema", {}).get("required"))
call, _, status = rpc(
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
     "params": {"name": "searchProducts", "arguments": {"query": "Balea"}}})
print("CALL_SUCCESS", status == 200, "JSONRPC_ERROR", repr(call.get("error", {}))[:350])
res = call.get("result") or {}
print("RESULT_KEYS", list(res), "IS_ERROR", res.get("isError"))
structured = res.get("structuredContent")
print("STRUCTURED_TYPE", type(structured).__name__,
      "STRUCTURED_KEYS", list(structured)[:15] if isinstance(structured, dict) else [])
blocks = res.get("content") or []
print("BLOCKS", len(blocks), [b.get("type") for b in blocks[:5] if isinstance(b, dict)])
for b in blocks[:1]:
    if not isinstance(b, dict): continue
    t = b.get("text")
    if isinstance(t, str):
        print("TEXT_LEN", len(t))
        print("PUBLIC_TEXT_PREFIX", repr(t[:1600]))
if isinstance(structured, dict):
    print("STRUCTURED_NAMES", [(k, type(v).__name__,
          len(v) if isinstance(v, (dict, list)) else None)
          for k, v in list(structured.items())[:15]])


payload = (res.get("structuredContent") or {}).get("result")
if isinstance(payload, str):
    try:
        parsed = json.loads(payload)
    except ValueError:
        parsed = payload
    print("RESULT_WRAPPED_TYPE", type(parsed).__name__)
    if isinstance(parsed, list):
        print("TOON_FRAGMENTS", len(parsed))
        if parsed and isinstance(parsed[0], str):
            print("TOON_HEADER", parsed[0].splitlines()[0][:450])
            print("TOON_LINES", len(parsed[0].splitlines()))

# Does dm support exact GTIN lookup in searchProducts as this integration needs?
barcode_call, _, _ = rpc(
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
     "params": {"name": "searchProducts",
                "arguments": {"query": "4070765017526"}}})
barcode = (barcode_call.get("result") or {}).get("structuredContent") or {}
barval = barcode.get("result")
if isinstance(barval, str):
    try:
        decoded = json.loads(barval)
    except ValueError:
        decoded = barval
    print("GTIN_QUERY_TYPE", type(decoded).__name__)
    if isinstance(decoded, list) and decoded and isinstance(decoded[0], str):
        print("GTIN_QUERY_FIRST_HEADER", decoded[0].splitlines()[0][:350])
        print("GTIN_QUERY_FOUND_EXACT", "4070765017526" in decoded[0])
else:
    print("GTIN_QUERY_RESULT_TYPE", type(barval).__name__)


name_call, _, _ = rpc(
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
     "params": {"name": "searchProducts",
                "arguments": {"query": "Balea Anti-Pickel Patches Hydrokolloid"}}})
nameval = ((name_call.get("result") or {}).get("structuredContent") or {}).get("result")
if isinstance(nameval, str):
    try:
        decoded = json.loads(nameval)
    except ValueError:
        decoded = nameval
    if isinstance(decoded, list) and decoded and isinstance(decoded[0], str):
        print("TITLE_QUERY_FIRST_HEADER", decoded[0].splitlines()[0][:120])
        print("TITLE_QUERY_FOUND_EXACT", "4070765017526" in decoded[0])


# Validate the branch's real adapter directly against the public response
# (no Home Assistant installation and no shopping-list access).
import importlib
import pathlib
import sys
import types
root = pathlib.Path(__file__).resolve().parents[1] / "custom_components"
for package, directory in (("custom_components", root),
                           ("custom_components.einkaufsliste",
                            root / "einkaufsliste")):
    if package not in sys.modules:
        obj = types.ModuleType(package)
        obj.__path__ = [str(directory)]
        sys.modules[package] = obj
adapter = importlib.import_module("custom_components.einkaufsliste.dm_mcp")
results = adapter.parse_dm_products(name_call)
print("BRANCH_ADAPTER_COUNT", len(results))
import csv, io, collections
if isinstance(nameval, str):
    try:
        chunks = json.loads(nameval)
    except ValueError:
        chunks = [nameval]
    if isinstance(chunks, list) and chunks and isinstance(chunks[0], str):
        table = chunks[0]
        header, _, data_body = table.partition("\n")
        import re
        shape = re.fullmatch(r"products\[(\d{1,2})\]\{([A-Za-z][A-Za-z0-9_,]*)\}:", header.strip())
        print("TOON_HEADER_MATCH", bool(shape))
        if shape:
            cols = shape.group(2).split(",")
            print("TOON_DECLARED_ROWS", shape.group(1), "TOON_COLUMNS", len(cols))
            print("TOON_REQUIRED_FIELDS", set(("gtin", "title", "price", "appLink")) <= set(cols))
            try:
                csvrows = list(csv.reader(io.StringIO(data_body), strict=True, skipinitialspace=True))
                print("TOON_CSV_ROW_COUNT", len(csvrows))
                print("TOON_CSV_LENGTHS", sorted(collections.Counter(len(row) for row in csvrows).items()))
                print("TOON_FIRST_IDENT_LEN", len(csvrows[0][0]) if csvrows and csvrows[0] else 0)
                print("TOON_FIRST_PRICE_REPR", repr(csvrows[0][cols.index("price")])[:70] if csvrows and len(csvrows[0]) == len(cols) else "not-aligned")
            except csv.Error as err:
                print("TOON_CSV_ERROR", repr(str(err))[:130])

exact = [r for r in results if r["product_code"] == "4070765017526"]
print("BRANCH_ADAPTER_EXACT_GTIN", len(exact))
if exact:
    print("BRANCH_ADAPTER_EXACT_PRICE", exact[0]["price_eur"],
          "SOURCE", exact[0]["source_label"])
if not exact:
    raise SystemExit("Name-based exact dm product failed safe TOON decoding")
