"""Einkaufsliste integration for read-only Home Assistant shopping-price display."""
import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers.storage import Store

from .const import DOMAIN, PLATFORMS
from .coordinator import EinkaufslisteCoordinator
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_markets
from .open_prices import valid_ean
from .product_selection import (
    MARKET_NAMES, selection_key, validate_selection,
)

SERVICE_MARKETS = "set_markets"
SERVICE_VARIANT = "choose_variant"
SERVICE_BARCODE = "link_barcode"
SERVICE_KAUFLAND = "link_kaufland_offer"
SERVICE_KAUFLAND_UNLINK = "unlink_kaufland_offer"
SERVICE_SEARCH = "search_product_offers"
SERVICE_SELECT = "set_product_choice"
SERVICE_CLEAR = "clear_product_choice"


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


async def _async_search_product_offers(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    return coordinator.search_market_offers(
        call.data["market"], call.data.get("query", ""))


async def _async_set_product_choice(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    key = selection_key(call.data["product"])
    market = call.data["market"]
    article_no = call.data.get("article_no", "")
    if (market == "kaufland" and article_no and
            "kaufland" not in coordinator.markets()):
        raise vol.Invalid("Kaufland ist in der Integration nicht aktiviert")
    try:
        selected = validate_selection(
            market, article_no, coordinator.kaufland_promotions)
    except ValueError as exc:
        raise vol.Invalid(str(exc)) from exc
    coordinator.store.data.setdefault("product_selections", {})[key] = selected
    await coordinator.store.async_save()
    await coordinator.async_request_refresh()


async def _async_clear_product_choice(call: ServiceCall):
    coordinator = _find_entry(call.hass, call.data["entry_id"])
    key = selection_key(call.data["product"])
    coordinator.store.data.setdefault("product_selections", {}).pop(key, None)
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
    if not hass.services.has_service(DOMAIN, SERVICE_SEARCH):
        hass.services.async_register(
            DOMAIN, SERVICE_SEARCH, _async_search_product_offers,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("market"): vol.In(tuple(MARKET_NAMES)),
                vol.Optional("query", default=""): vol.All(str, vol.Length(max=120)),
            }),
            supports_response=SupportsResponse.ONLY,
        )
        hass.services.async_register(
            DOMAIN, SERVICE_SELECT, _async_set_product_choice,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product"): str,
                vol.Required("market"): vol.In(tuple(MARKET_NAMES)),
                vol.Optional("article_no", default=""): str,
            }),
        )
        hass.services.async_register(
            DOMAIN, SERVICE_CLEAR, _async_clear_product_choice,
            schema=vol.Schema({
                vol.Required("entry_id"): str,
                vol.Required("product"): str,
            }),
        )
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
            hass.services.async_remove(DOMAIN, SERVICE_SEARCH)
            hass.services.async_remove(DOMAIN, SERVICE_SELECT)
            hass.services.async_remove(DOMAIN, SERVICE_CLEAR)
    return unloaded
