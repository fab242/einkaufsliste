"""Smoke test against real Home Assistant core: setup, services, PDF intake, confirm, packages.

Run from the repository root: python -m pytest tests_ha -o asyncio_mode=auto
Requires pytest-homeassistant-custom-component and pypdf (see CI). Synthetic data only.
"""
import base64
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components.einkaufsliste.coordinator as coord

DOMAIN = "einkaufsliste"
EAN = "4006381333931"


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


def make_pdf(lines):
    esc = lambda s: s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = "BT /F1 10 Tf 14 TL 50 800 Td " + " ".join(f"({esc(l)}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def bon(nr):
    return make_pdf([
        "Kaufland", "Preis EUR",
        "Synthetisches Produkt A     1,29 A",
        "Synthetisches Produkt B     0,99 A",
        "Summe     2,28",
        "Datum: 25.10.2026 Zeit: 10:00:00",
        "Filiale: 5233 Kasse: 01",
        f"Bon: {nr}",
    ])


def pending_state(hass):
    found = [s for s in hass.states.async_all("sensor") if "pending_receipts" in s.attributes]
    assert len(found) == 1, [s.entity_id for s in hass.states.async_all("sensor")]
    return found[0]


async def test_setup_import_confirm_clear(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"todo_entity": "todo.wocheneinkauf", "markets": ["dm", "kaufland"]})
    entry.add_to_hass(hass)
    with patch.object(coord.EinkaufslisteCoordinator, "_async_update_data", return_value=[]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    services = hass.services.async_services()[DOMAIN]
    for name in ("import_receipt_pdf", "confirm_receipt_pending", "clear_receipt_pending",
                 "list_kaufland_packages", "confirm_kaufland_package", "revoke_kaufland_package",
                 "search_products", "record_receipt_price", "list_receipt_prices"):
        assert name in services, name
    print("services:", sorted(services))
    state = pending_state(hass)
    print("pending sensor:", state.entity_id, state.state)
    assert state.attributes["entry_id"] == entry.entry_id
    assert state.attributes["pending_receipts"] == []

    # Upload exactly like the card: base64 via service with response.
    res = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000042")).decode()},
        blocking=True, return_response=True)
    print("import response:", {k: res[k] for k in ("bon_date", "item_count")})
    assert res["item_count"] == 2 and res["bon_date"] == "2026-10-25"
    state = pending_state(hass)
    rec = state.attributes["pending_receipts"][0]
    assert len(rec["items"]) == 2 and rec["items"][0]["unit_eur"] == "1.29"
    fp = rec["bon_fingerprint"]

    packages = await hass.services.async_call(DOMAIN, "list_kaufland_packages", {"entry_id": entry.entry_id},
                                              blocking=True, return_response=True)
    assert isinstance(packages["variants"], list) and packages["confirmed"] == []
    variant = packages["variants"][0]["variant_id"]
    await hass.services.async_call(DOMAIN, "confirm_kaufland_package", {
        "entry_id": entry.entry_id, "product_code": EAN, "variant_id": variant,
        "pack_quantity": 500, "pack_unit": "g", "confirmed": True}, blocking=True)
    packages = await hass.services.async_call(DOMAIN, "list_kaufland_packages", {"entry_id": entry.entry_id},
                                              blocking=True, return_response=True)
    assert [p["product_code"] for p in packages["confirmed"]] == [EAN]
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "confirm_kaufland_package", {
            "entry_id": entry.entry_id, "product_code": EAN, "variant_id": variant,
            "pack_quantity": "500", "pack_unit": "g", "confirmed": True}, blocking=True)
    await hass.services.async_call(DOMAIN, "revoke_kaufland_package", {
        "entry_id": entry.entry_id, "product_code": EAN}, blocking=True)
    print("package confirm/revoke ok")

    out = await hass.services.async_call(DOMAIN, "confirm_receipt_pending", {
        "entry_id": entry.entry_id, "fingerprint": fp,
        "selections_json": f'[{{"index":0,"product_code":"{EAN}","price_eur":"1.29"}}]'},
        blocking=True, return_response=True)
    print("confirm response:", out)
    assert out["imported"] == 1
    assert pending_state(hass).attributes["pending_receipts"] == []
    rows = await hass.services.async_call(DOMAIN, "list_receipt_prices", {
        "entry_id": entry.entry_id, "product_code": EAN}, blocking=True, return_response=True)
    assert rows["count"] == 1, rows

    # The confirmed bon text -> EAN pair is suggested on the next bon (still unconfirmed).
    nxt = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000050")).decode()},
        blocking=True, return_response=True)
    assert nxt["suggested_count"] == 1, nxt
    assert nxt["items"][0]["suggested_code"] == EAN and nxt["items"][1]["suggested_code"] is None
    assert pending_state(hass).attributes["pending_receipts"][0]["items"][0]["suggested_code"] == EAN
    rows = await hass.services.async_call(DOMAIN, "list_receipt_prices", {
        "entry_id": entry.entry_id, "product_code": EAN}, blocking=True, return_response=True)
    assert rows["count"] == 1, "a suggestion alone never stores a price"
    await hass.services.async_call(DOMAIN, "clear_receipt_pending", {
        "entry_id": entry.entry_id, "fingerprint": nxt["fingerprint"]}, blocking=True)

    # Same bon again is rejected; a second bon can be discarded.
    with pytest.raises(Exception) as err:
        await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
            "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000042")).decode()},
            blocking=True, return_response=True)
    print("duplicate:", err.value)
    res2 = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000043")).decode()},
        blocking=True, return_response=True)
    await hass.services.async_call(DOMAIN, "clear_receipt_pending", {
        "entry_id": entry.entry_id, "fingerprint": res2["fingerprint"]}, blocking=True)
    assert pending_state(hass).attributes["pending_receipts"] == []

    # Card-style call without return_response must still work for the optional-response service.
    await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000044")).decode()}, blocking=True)
    assert len(pending_state(hass).attributes["pending_receipts"]) == 1

    # Explicit reset: refused without confirm, then wipes prices, pending bons and the
    # duplicate register so the very same bon can be imported again.
    assert "reset_price_data" in hass.services.async_services()[DOMAIN]
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "reset_price_data", {
            "entry_id": entry.entry_id, "confirm": False}, blocking=True)
    assert len(pending_state(hass).attributes["pending_receipts"]) == 1
    reset = await hass.services.async_call(DOMAIN, "reset_price_data", {
        "entry_id": entry.entry_id, "confirm": True}, blocking=True, return_response=True)
    print("reset response:", reset)
    assert reset["removed"]["receipt_prices"] == 1 and reset["pending_receipts_cleared"] == 1
    assert pending_state(hass).attributes["pending_receipts"] == []
    rows = await hass.services.async_call(DOMAIN, "list_receipt_prices", {
        "entry_id": entry.entry_id, "product_code": EAN}, blocking=True, return_response=True)
    assert rows["count"] == 0, rows
    again = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000042")).decode()},
        blocking=True, return_response=True)
    assert again["item_count"] == 2 and again["suggested_count"] == 0

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_simple_bon_flow(hass):
    """0.10.0: suggestions per list name, save without EAN, remembered next time, scan."""
    from unittest.mock import AsyncMock
    from custom_components.einkaufsliste.off_catalog import CatalogSearch
    entry = MockConfigEntry(domain=DOMAIN, data={"todo_entity": "todo.wocheneinkauf", "markets": ["kaufland"]})
    entry.add_to_hass(hass)
    with patch.object(coord.EinkaufslisteCoordinator, "_async_update_data", return_value=[]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    services = hass.services.async_services()[DOMAIN]
    for name in ("receipt_suggestions", "receipt_match_scan", "save_receipt_items"):
        assert name in services, name
    store = hass.data[DOMAIN][entry.entry_id].store

    res = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000060")).decode()},
        blocking=True, return_response=True)
    fp = res["fingerprint"]
    sug = await hass.services.async_call(DOMAIN, "receipt_suggestions", {
        "entry_id": entry.entry_id, "fingerprint": fp, "names": ["Produkt A", "Brot"]},
        blocking=True, return_response=True)
    by = {a["name"]: a for a in sug["assignments"]}
    assert by["Produkt A"]["index"] == 0 and by["Brot"]["index"] is None, sug
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "save_receipt_items", {
            "entry_id": entry.entry_id, "fingerprint": fp,
            "assignments_json": '[{"index":0,"name":"Produkt A","price_eur":"1.00"}]'}, blocking=True)
    out = await hass.services.async_call(DOMAIN, "save_receipt_items", {
        "entry_id": entry.entry_id, "fingerprint": fp,
        "assignments_json": '[{"index":0,"name":"Produkt A","product_code":"","price_eur":"1.29"}]'},
        blocking=True, return_response=True)
    assert out == {"saved": 1, "with_ean": 0}, out
    assert store.data["item_receipt_prices"]["produkt a"][0]["price_eur"] == "1.29"
    assert pending_state(hass).attributes["pending_receipts"] == []

    # Next bon: remembered; an unknown scan (catalogue offline) changes nothing.
    nxt = await hass.services.async_call(DOMAIN, "import_receipt_pdf", {
        "entry_id": entry.entry_id, "pdf_base64": base64.b64encode(bon("000061")).decode()},
        blocking=True, return_response=True)
    sug = await hass.services.async_call(DOMAIN, "receipt_suggestions", {
        "entry_id": entry.entry_id, "fingerprint": nxt["fingerprint"], "names": ["Produkt A"]},
        blocking=True, return_response=True)
    assert sug["assignments"][0]["source"] == "remembered", sug
    with patch.object(CatalogSearch, "lookup_code", AsyncMock(return_value=None)) as lookup:
        hit = await hass.services.async_call(DOMAIN, "receipt_match_scan", {
            "entry_id": entry.entry_id, "fingerprint": nxt["fingerprint"], "ean": EAN,
            "names": ["Produkt A"]}, blocking=True, return_response=True)
    assert lookup.await_count == 1
    assert hit["index"] is None and hit["name"] is None, hit
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_favourite_categories(hass):
    """0.11.0: editable categories via real service schemas; defaults, save, errors, reload."""
    entry = MockConfigEntry(domain=DOMAIN, data={"todo_entity": "todo.wocheneinkauf", "markets": ["kaufland"]})
    entry.add_to_hass(hass)
    with patch.object(coord.EinkaufslisteCoordinator, "_async_update_data", return_value=[]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    services = hass.services.async_services()[DOMAIN]
    assert "list_categories" in services and "save_categories" in services
    store = hass.data[DOMAIN][entry.entry_id].store

    first = await hass.services.async_call(DOMAIN, "list_categories", {"entry_id": entry.entry_id},
                                           blocking=True, return_response=True)
    assert first["count"] == 8 and first["categories"][-1]["name"] == "Sonstiges", first
    assert "categories" not in store.data, "reading must not persist anything"
    assert first["custom"] is False

    out = await hass.services.async_call(DOMAIN, "save_categories", {
        "entry_id": entry.entry_id,
        "categories": [{"name": "Tiefkühl", "icon": "mdi:snowflake"},
                       {"name": "Milchprodukte", "icon": "mdi:cheese", "aliases": ["Milch, Käse & Eier"]}]},
        blocking=True, return_response=True)
    assert [c["name"] for c in out["categories"]] == ["Tiefkühl", "Milchprodukte", "Sonstiges"], out
    again = await hass.services.async_call(DOMAIN, "list_categories", {"entry_id": entry.entry_id},
                                           blocking=True, return_response=True)
    assert again["categories"] == out["categories"]
    assert again["custom"] is True
    assert again["categories"][1]["aliases"] == ["Milch, Käse & Eier"]

    for bad in ([], [{"name": ""}], [{"name": "A"}, {"name": "a"}],
                [{"name": "A", "icon": "cheese"}], [{"name": "A", "color": "red"}], "x"):
        with pytest.raises(Exception):
            await hass.services.async_call(DOMAIN, "save_categories", {
                "entry_id": entry.entry_id, "categories": bad}, blocking=True, return_response=True)
    still = await hass.services.async_call(DOMAIN, "list_categories", {"entry_id": entry.entry_id},
                                           blocking=True, return_response=True)
    assert still["categories"] == out["categories"], "rejected input must not change anything"
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "list_categories", {"entry_id": "unknown"},
                                       blocking=True, return_response=True)


async def test_print_archive(hass):
    """0.12.0: archive of printed lists via real service schemas; max 10, newest first, errors."""
    entry = MockConfigEntry(domain=DOMAIN, data={"todo_entity": "todo.wocheneinkauf", "markets": ["kaufland"]})
    entry.add_to_hass(hass)
    with patch.object(coord.EinkaufslisteCoordinator, "_async_update_data", return_value=[]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    services = hass.services.async_services()[DOMAIN]
    assert "list_archive" in services and "archive_list" in services
    store = hass.data[DOMAIN][entry.entry_id].store

    empty = await hass.services.async_call(DOMAIN, "list_archive", {"entry_id": entry.entry_id},
                                           blocking=True, return_response=True)
    assert empty == {"lists": [], "count": 0, "max": 10}
    assert "archive" not in store.data, "reading must not persist anything"

    for n in range(11):
        out = await hass.services.async_call(DOMAIN, "archive_list", {
            "entry_id": entry.entry_id,
            "items": [{"summary": f"Artikel {n}", "description": "2"}, {"summary": "Brot", "description": None}]},
            blocking=True, return_response=True)
    assert out["count"] == 10 and out["dropped"] == 1, out
    listed = await hass.services.async_call(DOMAIN, "list_archive", {"entry_id": entry.entry_id},
                                            blocking=True, return_response=True)
    assert listed["count"] == 10
    assert listed["lists"][0]["id"] == out["id"]
    assert listed["lists"][0]["items"] == [{"summary": "Artikel 10", "description": "2"},
                                           {"summary": "Brot", "description": ""}]
    assert "Artikel 0" not in [r["items"][0]["summary"] for r in listed["lists"]], "oldest dropped"

    for bad in ([], [{"summary": ""}], [{"summary": "A", "uid": "x"}], "x"):
        with pytest.raises(Exception):
            await hass.services.async_call(DOMAIN, "archive_list", {
                "entry_id": entry.entry_id, "items": bad}, blocking=True, return_response=True)
    still = await hass.services.async_call(DOMAIN, "list_archive", {"entry_id": entry.entry_id},
                                           blocking=True, return_response=True)
    assert still == listed, "rejected input must not change anything"
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "list_archive", {"entry_id": "unknown"},
                                       blocking=True, return_response=True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
