"""Einkaufsliste integration for read-only Home Assistant shopping-price display."""
import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, PLATFORMS
from .coordinator import EinkaufslisteCoordinator
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_markets
from .open_prices import valid_ean
from .dm_mcp import fetch_dm_product_page
from .kaufland_receipt_pdf import parse_pdf_base64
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
SERVICE_KAUFLAND_PDF_PREVIEW = "preview_kaufland_receipt_pdf"
SERVICE_KAUFLAND_PDF_CONFIRM = "confirm_kaufland_receipt_pdf"


class PreferenceStore:
    def __init__(self, store, data):
        self.store = store
        self.data = data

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
    coordinator.store.data.setdefault("barcode_links", {})[variant_id] = barcode
    await coordinator.store.async_save()
    await coordinator.async_request_refresh()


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
    coordinator.store.data.setdefault("kaufland_offer_links", {})[
        variant_id] = article_no
    await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_unlink_kaufland_offer(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    if call.data["variant_id"] not in {v.id for v in DEFAULT_CATALOG.variants}:
        raise vol.Invalid("Unbekannte Produktvariante")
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
    append_receipts(coordinator.store.data, [row])
    await coordinator.store.async_save()
    coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()


async def _async_import_receipt_prices(call: ServiceCall):
    """Atomic JSON import: accept only a small array of validated receipt lines."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    rows = parse_receipt_import(call.data["lines_json"])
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


async def _async_preview_kaufland_receipt_pdf(call: ServiceCall):
    """Explicit upload: parse in executor, return preview; no file persistence."""
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        digest, preview = await call.hass.async_add_executor_job(
            parse_pdf_base64, call.data["pdf_base64"])
        async with coordinator.kaufland_receipt_import_lock:
            return coordinator.kaufland_receipt_session.preview(
                digest, preview,
                coordinator.store.data.get("kaufland_receipt_hashes", []))
    except ValueError as err:
        raise vol.Invalid(str(err)) from None


async def _async_confirm_kaufland_receipt_pdf(call: ServiceCall):
    """Commit only independently confirmed EANs and package prices.

    The hash is written together with the selected prices to the existing
    Home Assistant Store. A rejected or repeated confirmation stores nothing.
    """
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    async with coordinator.kaufland_receipt_import_lock:
        try:
            digest, rows = coordinator.kaufland_receipt_session.prepare_confirmation(
                call.data["token"], call.data["selections_json"],
                coordinator.store.data)
            original_prices = coordinator.store.data.get("receipt_prices")
            original_hashes = coordinator.store.data.get("kaufland_receipt_hashes")
            count = append_receipts(coordinator.store.data, rows)
            coordinator.store.data["kaufland_receipt_hashes"] = [
                *(original_hashes or []), digest]
            try:
                await coordinator.store.async_save()
            except Exception:
                # Restore the in-memory store if persistence fails.
                if original_prices is None:
                    coordinator.store.data.pop("receipt_prices", None)
                else:
                    coordinator.store.data["receipt_prices"] = original_prices
                if original_hashes is None:
                    coordinator.store.data.pop("kaufland_receipt_hashes", None)
                else:
                    coordinator.store.data["kaufland_receipt_hashes"] = original_hashes
                raise
        except ValueError as err:
            raise vol.Invalid(str(err)) from None
        coordinator.kaufland_receipt_session.clear()
        coordinator._selected_price_cache.clear()
    await coordinator.async_request_refresh()
    return {"imported": count, "market": "kaufland"}


async def _async_remove_receipt_price(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    if remove_receipt(coordinator.store.data, call.data["receipt_id"]):
        await coordinator.store.async_save()
        coordinator._selected_price_cache.clear()
        await coordinator.async_request_refresh()


async def _async_clear_product(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    try:
        choices = coordinator.store.data.setdefault("item_selections", {})
        changed = clear_selection(choices, call.data["product"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    if changed:
        await coordinator.store.async_save()
        await coordinator.async_request_refresh()


async def async_setup_entry(hass, entry):
    storage = Store(hass, 1, DOMAIN + "_" + entry.entry_id)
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
            DOMAIN, SERVICE_KAUFLAND_PDF_PREVIEW,
            _async_preview_kaufland_receipt_pdf,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("pdf_base64"): vol.All(str, vol.Length(max=1400000)),
            }), supports_response=SupportsResponse.ONLY)
        hass.services.async_register(
            DOMAIN, SERVICE_KAUFLAND_PDF_CONFIRM,
            _async_confirm_kaufland_receipt_pdf,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("token"): vol.All(str, vol.Length(min=16, max=128)),
                vol.Required("selections_json"): vol.All(
                    str, vol.Length(min=2, max=15000)),
            }), supports_response=SupportsResponse.ONLY)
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
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_PDF_PREVIEW)
            hass.services.async_remove(DOMAIN, SERVICE_KAUFLAND_PDF_CONFIRM)
    return unloaded
