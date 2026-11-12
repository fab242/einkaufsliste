"""Einkaufsliste integration for read-only Home Assistant shopping-price display."""
import asyncio
import base64

import voluptuous as vol
from datetime import datetime, timezone

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .kaufland_pending_confirm import async_commit_pending, with_suggestions
from .price_reset import async_reset_price_data
from homeassistant.util import dt as dt_util

from . import archive, categories, receipt_items
from .const import DOMAIN, PLATFORMS, SENSOR_RECEIPT_PENDING
from .coordinator import EinkaufslisteCoordinator
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_markets
from .open_prices import valid_ean
from .kaufland_package_confirmation import (
    async_confirm_package, async_revoke_package, list_confirmations,
)
from .dm_mcp import fetch_dm_product_page
from .receipt_prices import (
    validate_receipt_line, parse_receipt_import, append_receipts,
    remove_receipt, list_receipt_prices,
)
from .product_picker import (selection_key, catalog_search, validate_selection,
                             validate_catalog_selection, clear_selection, MARKET_LABELS)

SERVICE_MARKETS = "set_markets"
SERVICE_VARIANT = "choose_variant"
SERVICE_BARCODE = "link_barcode"
SERVICE_KAUFLAND = "link_kaufland_offer"
SERVICE_KAUFLAND_UNLINK = "unlink_kaufland_offer"
SERVICE_PRODUCT_SEARCH = "search_products"
SERVICE_PRODUCT_CHOICE = "choose_product"
SERVICE_PRODUCT_CLEAR = "clear_product_choice"
SERVICE_RECEIPT_ADD = "record_receipt_price"
SERVICE_RECEIPT_IMPORT = "import_receipt_prices"
SERVICE_RECEIPT_REMOVE = "remove_receipt_price"
SERVICE_RECEIPT_LIST = "list_receipt_prices"
SERVICE_KAUFLAND_PACKAGES = "list_kaufland_packages"
SERVICE_KAUFLAND_PACKAGE_CONFIRM = "confirm_kaufland_package"
SERVICE_KAUFLAND_PACKAGE_REVOKE = "revoke_kaufland_package"
SERVICE_RECEIPT_PDF = "import_receipt_pdf"
SERVICE_RECEIPT_PDF_CLEAR = "clear_receipt_pending"
SERVICE_RECEIPT_PDF_CONFIRM = "confirm_receipt_pending"
SERVICE_PRICE_RESET = "reset_price_data"
SERVICE_BON_SUGGEST = "receipt_suggestions"
SERVICE_BON_SCAN = "receipt_match_scan"
SERVICE_BON_SAVE = "save_receipt_items"
SERVICE_CATEGORIES = "list_categories"
SERVICE_CATEGORIES_SAVE = "save_categories"
SERVICE_ARCHIVE_LIST = "list_archive"
SERVICE_ARCHIVE_ADD = "archive_list"


class PreferenceStore:
    def __init__(self, store, data):
        self.store = store
        self.data = data
        # Shared across all preference/receipt writers, including offline bridge.
        self.lock = asyncio.Lock()

    async def async_save(self):
        await self.store.async_save(self.data)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True


def _find_entry(hass, entry_id):
    coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
    if coordinator is None:
        raise vol.Invalid("Unbekannter Eintrag")
    return coordinator


async def _async_set_markets(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    markets = choose_markets(call.data["markets"])
    call.hass.config_entries.async_update_entry(
        coordinator.entry, options={**coordinator.entry.options, "markets": list(markets)})
    await coordinator.async_request_refresh()


async def _async_choose_variant(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    name, variant_id = call.data["product"], call.data["variant_id"]
    allowed = {v.id for v in DEFAULT_CATALOG.identify(name).candidates}
    if variant_id not in allowed:
        raise vol.Invalid("Variante ist keine gültige Auswahl für diesen Produktnamen")
    async with coordinator.store.lock:
        coordinator.store.data.setdefault("choices", {})[normalize(name)] = variant_id
        await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_link_barcode(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    variant_id = call.data["variant_id"]
    barcode = call.data["barcode"]
    if variant_id not in {v.id for v in DEFAULT_CATALOG.variants}:
        raise vol.Invalid("Unbekannte Variante")
    if not valid_ean(barcode):
        raise vol.Invalid("Ungültige EAN-8/EAN-13")
    async with coordinator.store.lock:
        coordinator.store.data.setdefault("barcode_links", {})[variant_id] = barcode
        await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_list_kaufland_packages(call: ServiceCall):
    """Only authenticated HA service callers receive confirmed EAN/pack data."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    async with coordinator.store.lock:
        return list_confirmations(coordinator.store.data)


async def _async_confirm_kaufland_package(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        await async_confirm_package(
            coordinator.store, call.data["product_code"],
            call.data["variant_id"], call.data["pack_quantity"],
            call.data["pack_unit"], confirmed=call.data["confirmed"],
        )
    except ValueError as err:
        raise vol.Invalid(str(err)) from err


async def _async_revoke_kaufland_package(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        await async_revoke_package(coordinator.store, call.data["product_code"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err


async def _async_link_kaufland_offer(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    variant_id = call.data["variant_id"]
    article_no = call.data["article_no"]
    if variant_id not in {v.id for v in DEFAULT_CATALOG.variants}:
        raise vol.Invalid("Unbekannte Produktvariante")
    matches = [
        promotion for promotion in coordinator.kaufland_promotions
        if promotion.article_no == article_no
    ]
    if len(matches) != 1:
        raise vol.Invalid("Artikelnummer nicht eindeutig in aktuellen Kaufland-Angeboten")
    async with coordinator.store.lock:
        coordinator.store.data.setdefault("kaufland_offer_links", {})[
            variant_id] = article_no
        await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_unlink_kaufland_offer(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    if call.data["variant_id"] not in {v.id for v in DEFAULT_CATALOG.variants}:
        raise vol.Invalid("Unbekannte Produktvariante")
    async with coordinator.store.lock:
        coordinator.store.data.setdefault("kaufland_offer_links", {}).pop(
            call.data["variant_id"], None)
        await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_search_products(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    market, query = call.data["market"], call.data["query"]
    source = call.data.get("source", "offers")
    if market not in MARKET_LABELS:
        raise vol.Invalid("Unbekannter Markt")
    if not isinstance(query, str) or len(query) > 160:
        raise vol.Invalid("Suchbegriff zu lang")
    if source == "catalog":
        try:
            search = await coordinator.catalog.search(
                async_get_clientsession(call.hass), query,
                page=call.data.get("page", 1))
        except LookupError as err:
            raise vol.Invalid(str(err)) from err
        return {
            "products": search["products"], "has_more": search["has_more"],
            "market": market, "source": "catalog",
            "available": True,
            "source_label": "Open Food Facts (Community-Produktkatalog)",
            "market_availability": "unknown",
            "price_disclaimer": "Keine Filialverfügbarkeit oder Regalpreise bestätigt",
        }
    if market == "dm":
        # Only a manual search sends this search term to dm. Do not infer prices
        # from a similar product or attach them before an exact EAN choice.
        try:
            result = await fetch_dm_product_page(
                async_get_clientsession(call.hass), query,
                page=call.data.get("page", 1),
                cache=coordinator.dm_search_cache)
            products = result["products"]
        except Exception:
            return {"products": [], "market": market, "source": "offers",
                    "available": False,
                    "price_disclaimer": "dm Online-Suche vorübergehend nicht verfügbar"}
        for product in products:
            coordinator.dm_catalog_products[product["product_code"]] = product
        if len(coordinator.dm_catalog_products) > 300:
            coordinator.dm_catalog_products = {
                p["product_code"]: p for p in products
            }
        return {
            "products": products, "market": market, "source": "offers",
            "available": True, "has_more": result["has_more"],
            "auto_refined_count": result["auto_refined_count"],
            "source_label": "Offizieller dm Online-Katalog",
            "price_disclaimer": "Onlinepreis, kein bestätigter Regalpreis",
        }
    matches = catalog_search(coordinator.kaufland_promotions, query) if (
        market == "kaufland" and coordinator.entry.options.get("parsebot_key")
    ) else []
    return {
        "products": [{**p, "product_source": "kaufland_promotion"}
                     for p in matches],
        "market": market, "source": "offers",
        "available": bool(market == "kaufland" and
                          coordinator.entry.options.get("parsebot_key")),
    }


async def _async_choose_product(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    name, market = call.data["product"], call.data["market"]
    article_no = call.data.get("article_no", "")
    product_code = call.data.get("product_code", "")
    if article_no and product_code:
        raise vol.Invalid("EAN oder Kaufland-Aktionsnummer wählen, nicht beides")
    try:
        if product_code:
            selection = validate_catalog_selection(
                name, market, product_code,
                lambda ean: coordinator.dm_catalog_products.get(ean)
                or coordinator.catalog.selected_product(ean))
        else:
            selection = validate_selection(
                name, market, article_no, coordinator.kaufland_promotions,
                current_market="kaufland")
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    async with coordinator.store.lock:
        coordinator.store.data.setdefault("item_selections", {})[
            selection_key(name)] = selection
        await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_record_receipt_price(call: ServiceCall):
    """Store one typed Bon price locally, never a full receipt or shopper PII."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    row = validate_receipt_line({
        k: v for k, v in call.data.items() if k != "entry_id"
    })
    async with coordinator.store.lock:
        append_receipts(coordinator.store.data, [row])
        await coordinator.store.async_save()
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()


async def _async_import_receipt_prices(call: ServiceCall):
    """Atomic JSON import: accept only a small array of validated receipt lines."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    rows = parse_receipt_import(call.data["lines_json"])
    async with coordinator.store.lock:
        append_receipts(coordinator.store.data, rows)
        await coordinator.store.async_save()
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()


async def _async_list_receipt_prices(call: ServiceCall):
    """Returns only specifically requested EAN records; never whole receipts."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    rows = list_receipt_prices(
        coordinator.store.data, product_code=call.data["product_code"],
        market=call.data.get("market"))
    return {"items": rows, "count": len(rows)}


async def _async_remove_receipt_price(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    async with coordinator.store.lock:
        changed = remove_receipt(coordinator.store.data, call.data["receipt_id"])
        if changed:
            await coordinator.store.async_save()
    if changed:
        coordinator._selected_price_cache.clear()
        await coordinator.async_request_refresh()


async def _async_clear_product(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        async with coordinator.store.lock:
            choices = coordinator.store.data.setdefault("item_selections", {})
            changed = clear_selection(choices, call.data["product"])
            if changed:
                await coordinator.store.async_save()
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    if changed:
        await coordinator.async_request_refresh()


def _receipt_pending_sensor(hass, entry_id):
    """Return the ReceiptPendingSensor for a config entry, or None."""
    from .sensor import ReceiptPendingSensor  # avoid circular at module level
    for platform in hass.data.get("entity_registry", {}).values() if False else []:
        pass  # unused path kept for clarity
    # Walk entity_component for the sensor platform
    component = hass.data.get("sensor")
    if component is None:
        return None
    for entity in component.entities:
        if (isinstance(entity, ReceiptPendingSensor)
                and entity._entry.entry_id == entry_id):
            return entity
    return None


async def _async_import_receipt_pdf(call: ServiceCall):
    """Parse a base64-encoded Kaufland PDF bon and store parsed items as pending."""
    from .kaufland_receipt import parse_kaufland_pdf  # local import

    coordinator = _find_entry(call.hass, call.data["entry_id"])
    raw_b64 = call.data["pdf_base64"].strip()
    # Validate size before decoding (base64 overhead ~4/3)
    if len(raw_b64) > 700_000:
        raise vol.Invalid("PDF zu groß (max 512 KiB)")
    try:
        pdf_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as err:
        raise vol.Invalid("Ungültiges Base64") from err
    if len(pdf_bytes) > 512_000:
        raise vol.Invalid("PDF zu groß (max 512 KiB)")

    try:
        result = parse_kaufland_pdf(pdf_bytes)
    except ValueError as err:
        raise vol.Invalid(f"Bon konnte nicht gelesen werden: {err}") from err

    sensor = _receipt_pending_sensor(call.hass, call.data["entry_id"])
    if sensor is None:
        raise vol.Invalid("Bon-Sensor nicht gefunden – Integration neu laden")

    imported_at = datetime.now(timezone.utc).isoformat()
    if result["fingerprint"] in coordinator.store.data.get("kaufland_receipt_hashes", []):
        raise vol.Invalid("Bon wurde bereits übernommen")
    items = with_suggestions(result["items"], coordinator.store.data)
    sensor.set_pending(
        fingerprint=result["fingerprint"],
        bon_date=result["date"],
        bon_store=result.get("store_label", ""),
        imported_at=imported_at,
        items=items,
        manual_price_required=result["manual_price_required"],
    )
    return {
        "fingerprint": result["fingerprint"],
        "bon_date": result["date"],
        "bon_store": result.get("store_label", ""),
        "item_count": len(items),
        "suggested_count": sum(1 for item in items if item.get("suggested_code")),
        "items": items,
    }


async def _async_confirm_receipt_pending(call: ServiceCall):
    """Explicitly confirmed historical price rows from existing iOS pending PDF."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    sensor = _receipt_pending_sensor(call.hass, call.data["entry_id"])
    fingerprint = call.data["fingerprint"]
    if sensor is None or fingerprint not in sensor._pending:
        raise vol.Invalid("Kein passender, noch ausstehender Kassenbon")
    pending = sensor._pending[fingerprint]
    try:
        count = await async_commit_pending(
            coordinator.store, pending, fingerprint, call.data["selections_json"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    sensor.clear_pending(fingerprint)
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()
    return {"imported": count, "market": "kaufland"}


async def _async_clear_receipt_pending(call: ServiceCall):
    """Discard pending receipt items (after manual confirmation or rejection)."""
    _find_entry(call.hass, call.data["entry_id"])
    sensor = _receipt_pending_sensor(call.hass, call.data["entry_id"])
    if sensor is None:
        return
    sensor.clear_pending(call.data["fingerprint"])


async def _async_reset_price_data(call: ServiceCall):
    """Explicitly wipe all price-related data (keeps list, markets, config)."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        removed = await async_reset_price_data(
            coordinator.store, confirm=call.data["confirm"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    sensor = _receipt_pending_sensor(call.hass, call.data["entry_id"])
    pending = sensor.clear_all_pending() if sensor is not None else 0
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()
    return {"removed": removed, "pending_receipts_cleared": pending}


def _pending_receipt(call):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    sensor = _receipt_pending_sensor(call.hass, call.data["entry_id"])
    fingerprint = call.data["fingerprint"]
    if sensor is None or fingerprint not in sensor._pending:
        raise vol.Invalid("Kein passender, noch ausstehender Kassenbon")
    return coordinator, sensor, sensor._pending[fingerprint]


async def _async_receipt_suggestions(call: ServiceCall):
    """Suggest one bon line per shopping-list name (read only)."""
    coordinator, _sensor, pending = _pending_receipt(call)
    try:
        rows = receipt_items.suggest(pending, call.data["names"], coordinator.store.data)
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    return {"assignments": rows,
            "manual_price_required": bool(pending.get("manual_price_required"))}


async def _async_receipt_match_scan(call: ServiceCall):
    """Map one scanned EAN to a bon line and list name (read only).

    Only on an explicit scan the EAN (never list text) may be looked up in
    Open Food Facts to get a product name for matching.
    """
    coordinator, _sensor, pending = _pending_receipt(call)
    ean, names = call.data["ean"], call.data["names"]
    try:
        hit = receipt_items.match_scan(pending, ean, names, coordinator.store.data)
        product = None
        if hit["index"] is None or hit["name"] is None:
            product = await coordinator.catalog.lookup_code(
                async_get_clientsession(call.hass), ean)
            if product:
                label = " ".join(p for p in (product.get("brand"), product["article_name"]) if p)
                hit = receipt_items.match_scan(
                    pending, ean, names, coordinator.store.data, product_name=label)
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    return {**hit, "product_name": product["article_name"] if product else None}


async def _async_save_receipt_items(call: ServiceCall):
    """Store reviewed bon prices per list name (+ optional EAN) atomically."""
    coordinator, sensor, pending = _pending_receipt(call)
    fingerprint = call.data["fingerprint"]
    try:
        result = await receipt_items.async_save(
            coordinator.store, pending, fingerprint, call.data["assignments_json"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    sensor.clear_pending(fingerprint)
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()
    return result


async def _async_list_categories(call: ServiceCall):
    """Favourite categories for the card (read only)."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    async with coordinator.store.lock:
        rows = categories.get_categories(coordinator.store.data)
        custom = categories.KEY in coordinator.store.data
    return {"categories": rows, "count": len(rows), "custom": custom}


async def _async_save_categories(call: ServiceCall):
    """Replace the category list; shopping list and favourites stay untouched."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        return await categories.async_save_categories(
            coordinator.store, call.data["categories"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err


async def _async_list_archive(call: ServiceCall):
    """Printed shopping lists, newest first (read only)."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    async with coordinator.store.lock:
        rows = archive.get_archive(coordinator.store.data)
    return {"lists": rows, "count": len(rows), "max": archive.MAX_LISTS}


async def _async_archive_list(call: ServiceCall):
    """Store printed items as a new archive list; the card removes them afterwards."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        return await archive.async_archive_list(
            coordinator.store, call.data["items"], dt_util.now())
    except ValueError as err:
        raise vol.Invalid(str(err)) from err


async def async_setup_entry(hass, entry):
    storage = Store(hass, 1, DOMAIN + "_" + entry.entry_id,
                    private=True, atomic_writes=True)
    store = PreferenceStore(storage, await storage.async_load() or {"choices": {}})
    coordinator = EinkaufslisteCoordinator(hass, entry, store)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    if not hass.services.has_service(DOMAIN, SERVICE_MARKETS):
        hass.services.async_register(
            DOMAIN, SERVICE_MARKETS, _async_set_markets,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("markets"): vol.All([str], vol.Length(min=1, max=2)),
            }),
        )
        hass.services.async_register(
            DOMAIN, SERVICE_VARIANT, _async_choose_variant,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product"): str,
                vol.Required("variant_id"): str,
            }),
        )
    if not hass.services.has_service(DOMAIN, SERVICE_BARCODE):
        hass.services.async_register(
            DOMAIN, SERVICE_BARCODE, _async_link_barcode,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("variant_id"): str,
                vol.Required("barcode"): str,
            }),
        )
    # Package confirmations are explicit HA service actions. They neither
    # fetch receipts nor trigger their import or any other background task.
    if not hass.services.has_service(DOMAIN, SERVICE_KAUFLAND_PACKAGES):
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND_PACKAGES, _async_list_kaufland_packages,
            schema=vol.Schema({vol.Required("entry_id"): str}),
            supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND_PACKAGE_CONFIRM, _async_confirm_kaufland_package,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product_code"): str,
                vol.Required("variant_id"): str,
                vol.Required("pack_quantity"): vol.All(int, vol.Range(min=1, max=1000000)),
                vol.Required("pack_unit"): vol.In(("g", "ml", "Stück")),
                vol.Required("confirmed"): bool,
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND_PACKAGE_REVOKE, _async_revoke_kaufland_package,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product_code"): str,
            }))
    if not hass.services.has_service(DOMAIN, SERVICE_KAUFLAND):
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND, _async_link_kaufland_offer,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("variant_id"): str,
                vol.Required("article_no"): vol.Match(r"^[0-9]{4,12}$"),
            }),
        )
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND_UNLINK, _async_unlink_kaufland_offer,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("variant_id"): str,
            }),
        )
    if not hass.services.has_service(DOMAIN, SERVICE_PRODUCT_SEARCH):
        hass.services.async_register(
            DOMAIN, SERVICE_PRODUCT_SEARCH, _async_search_products,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("query"): vol.All(str, vol.Length(max=160)),
                vol.Required("market"): vol.In(tuple(MARKET_LABELS)),
                vol.Optional("source", default="offers"): vol.In(("catalog", "offers")),
                vol.Optional("page", default=1): vol.All(int, vol.Range(min=1, max=25)),
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_PRODUCT_CHOICE, _async_choose_product,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product"): vol.All(str, vol.Length(min=1, max=160)),
                vol.Required("market"): vol.In(tuple(MARKET_LABELS)),
                vol.Optional("article_no", default=""): str,
                vol.Optional("product_code", default=""): str,
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_PRODUCT_CLEAR, _async_clear_product,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product"): vol.All(str, vol.Length(min=1, max=160)),
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_ADD, _async_record_receipt_price,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product_code"): str,
                vol.Required("market"): vol.In(("kaufland", "dm", "aldi", "nahkauf")),
                vol.Required("price_eur"): vol.Any(str, int, float),
                vol.Required("purchased_on"): str,
                vol.Optional("discounted", default=False): bool,
                vol.Optional("store_label", default=""): str,
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_IMPORT, _async_import_receipt_prices,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("lines_json"): vol.All(str, vol.Length(max=30000)),
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_REMOVE, _async_remove_receipt_price,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("receipt_id"): str,
            }))
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_LIST, _async_list_receipt_prices,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product_code"): str,
                vol.Optional("market"): vol.In(("kaufland", "dm", "aldi", "nahkauf")),
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_PDF, _async_import_receipt_pdf,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("pdf_base64"): vol.All(str, vol.Length(min=10, max=700_000)),
            }), supports_response=SupportsResponse.OPTIONAL)
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_PDF_CONFIRM, _async_confirm_receipt_pending,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("fingerprint"): vol.Match(r"^[0-9a-f]{64}$"),
                vol.Required("selections_json"): vol.All(str, vol.Length(min=2, max=15000)),
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_RECEIPT_PDF_CLEAR, _async_clear_receipt_pending,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("fingerprint"): vol.All(str, vol.Length(min=16, max=128)),
            }))
    if not hass.services.has_service(DOMAIN, SERVICE_PRICE_RESET):
        hass.services.async_register(
            DOMAIN, SERVICE_PRICE_RESET, _async_reset_price_data,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("confirm"): bool,
            }), supports_response=SupportsResponse.OPTIONAL)
    if not hass.services.has_service(DOMAIN, SERVICE_BON_SAVE):
        names = vol.All([vol.All(str, vol.Length(max=160))], vol.Length(max=300))
        fingerprint = vol.Match(r"^[0-9a-f]{64}$")
        hass.services.async_register(
            DOMAIN, SERVICE_BON_SUGGEST, _async_receipt_suggestions,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("fingerprint"): fingerprint,
                vol.Required("names"): names,
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_BON_SCAN, _async_receipt_match_scan,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("fingerprint"): fingerprint,
                vol.Required("ean"): vol.Match(r"^(?:\d{8}|\d{13})$"),
                vol.Required("names"): names,
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_BON_SAVE, _async_save_receipt_items,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("fingerprint"): fingerprint,
                vol.Required("assignments_json"): vol.All(str, vol.Length(min=2, max=30000)),
            }), supports_response=SupportsResponse.OPTIONAL)
    if not hass.services.has_service(DOMAIN, SERVICE_CATEGORIES):
        hass.services.async_register(
            DOMAIN, SERVICE_CATEGORIES, _async_list_categories,
            schema=vol.Schema({vol.Required("entry_id"): str}),
            supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_CATEGORIES_SAVE, _async_save_categories,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("categories"): vol.All(
                    [vol.Schema({
                        vol.Required("name"): vol.All(str, vol.Length(max=200)),
                        vol.Optional("icon"): vol.All(str, vol.Length(max=64)),
                        vol.Optional("aliases"): vol.All([vol.All(str, vol.Length(max=200))],
                                                         vol.Length(max=30)),
                    })],
                    vol.Length(min=1, max=categories.MAX_CATEGORIES)),
            }), supports_response=SupportsResponse.OPTIONAL)
    if not hass.services.has_service(DOMAIN, SERVICE_ARCHIVE_LIST):
        hass.services.async_register(
            DOMAIN, SERVICE_ARCHIVE_LIST, _async_list_archive,
            schema=vol.Schema({vol.Required("entry_id"): str}),
            supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_ARCHIVE_ADD, _async_archive_list,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("items"): vol.All(
                    [vol.Schema({
                        vol.Required("summary"): vol.All(str, vol.Length(max=400)),
                        vol.Optional("description"): vol.Any(None, vol.All(str, vol.Length(max=400))),
                    })],
                    vol.Length(min=1, max=archive.MAX_ITEMS)),
            }), supports_response=SupportsResponse.OPTIONAL)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if not hass.data.get(DOMAIN):
            hass.services.async_remove(DOMAIN, SERVICE_MARKETS)
            hass.services.async_remove(DOMAIN, SERVICE_VARIANT)
            hass.services.async_remove(DOMAIN, SERVICE_BARCODE)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_UNLINK)
            hass.services.async_remove(DOMAIN, SERVICE_PRODUCT_SEARCH)
            hass.services.async_remove(DOMAIN, SERVICE_PRODUCT_CHOICE)
            hass.services.async_remove(DOMAIN, SERVICE_PRODUCT_CLEAR)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_ADD)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_IMPORT)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_REMOVE)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_LIST)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_PACKAGES)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_PACKAGE_CONFIRM)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_PACKAGE_REVOKE)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_PDF)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_PDF_CONFIRM)
            hass.services.async_remove(DOMAIN, SERVICE_RECEIPT_PDF_CLEAR)
            hass.services.async_remove(DOMAIN, SERVICE_PRICE_RESET)
            hass.services.async_remove(DOMAIN, SERVICE_BON_SUGGEST)
            hass.services.async_remove(DOMAIN, SERVICE_BON_SCAN)
            hass.services.async_remove(DOMAIN, SERVICE_BON_SAVE)
            hass.services.async_remove(DOMAIN, SERVICE_CATEGORIES)
            hass.services.async_remove(DOMAIN, SERVICE_CATEGORIES_SAVE)
            hass.services.async_remove(DOMAIN, SERVICE_ARCHIVE_LIST)
            hass.services.async_remove(DOMAIN, SERVICE_ARCHIVE_ADD)
    return unloaded
