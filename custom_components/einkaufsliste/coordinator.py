"""Home Assistant polling coordinator; never changes shopping-list items."""
import logging
from datetime import datetime, timezone
from datetime import timedelta
from urllib.parse import urlsplit

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, CONF_TODO, CONF_MARKETS, CONF_FEED
from .price_feed import parse_offers
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_offer
from .shopping_planner import choose_markets
from .open_prices import fetch_open_prices
from .dm_mcp import fetch_dm_mcp

_LOGGER = logging.getLogger(__name__)


class EinkaufslisteCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, store):
        super().__init__(hass, _LOGGER, name=DOMAIN,
                         update_interval=timedelta(minutes=30), config_entry=entry)
        self.entry = entry
        self.store = store

    def markets(self):
        return choose_markets(self.entry.options.get(
            CONF_MARKETS, self.entry.data[CONF_MARKETS]))

    async def _async_update_data(self):
        entity = self.entry.data[CONF_TODO]
        if self.hass.states.get(entity) is None:
            raise UpdateFailed(
                f"Einkaufsliste '{entity}' ist in Home Assistant nicht vorhanden. "
                "Bitte eine vorhandene todo-Entität konfigurieren."
            )
        try:
            todo = await self.hass.services.async_call(
                "todo", "get_items", {"entity_id": entity, "status": "needs_action"},
                blocking=True, return_response=True)
            items = todo.get(entity, {}).get("items", [])
            if not isinstance(items, list):
                raise ValueError("Ungültige Antwort von todo.get_items")
            url = self.entry.options.get(CONF_FEED, self.entry.data.get(CONF_FEED, ""))
            offers = []
            if url:
                async with async_get_clientsession(self.hass).get(
                    url, timeout=15, allow_redirects=False) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type="application/json")
                offers = parse_offers(payload, self.markets())
            result = []
            links = self.store.data.get("barcode_links", {})
            selected_markets = self.markets()
            community_offers = []
            dm_offers = []
            session = async_get_clientsession(self.hass)
            # Exact EAN links are user-confirmed; never guess from a product name.
            for variant_id, barcode in list(links.items())[:30]:
                if not isinstance(barcode, str):
                    continue
                try:
                    community_offers.extend(await fetch_open_prices(
                        session, barcode=barcode, variant_id=variant_id,
                        markets=selected_markets))
                except Exception as exc:
                    _LOGGER.warning("Open Prices lookup failed for %s: %s", variant_id, exc)
                if "dm" in selected_markets:
                    try:
                        dm_offers.extend(await fetch_dm_mcp(
                            session, gtin=barcode, variant_id=variant_id))
                    except Exception as exc:
                        _LOGGER.warning("dm MCP lookup failed for %s: %s", variant_id, exc)
            for item in items[:250]:
                if not isinstance(item, dict) or item.get("status") == "completed":
                    continue
                name = item.get("summary")
                if not isinstance(name, str) or not name.strip():
                    continue
                choice = self.store.data.get("choices", {}).get(normalize(name))
                line = choose_offer(name, (*offers, *dm_offers), selected_markets,
                                    preferred_id=choice, catalog=DEFAULT_CATALOG)
                if line["status"] == "ambiguous":
                    possibilities = DEFAULT_CATALOG.identify(name).candidates
                    line["candidate_labels"] = [{"id":p.id, "name":p.name}
                                                for p in possibilities]
                if line["status"] == "no_price" and community_offers:
                    from_observations = choose_offer(
                        name, community_offers, selected_markets,
                        preferred_id=choice, catalog=DEFAULT_CATALOG,
                        max_age=timedelta(hours=48))
                    if from_observations["status"] == "priced":
                        line = {**from_observations,
                                "price_origin": "crowdsourced_observation",
                                "price_warning": "Gemeldeter Preis, kein Live-Filialpreis"}
                if line["status"] == "priced" and "price_origin" not in line:
                    source_host = urlsplit(line.get("source", "")).hostname
                    line["price_origin"] = (
                        "dm_official_catalogue" if line.get("market") == "dm"
                        and source_host in {"www.dm.de", "dm.de"}
                        else "verified_feed"
                    )
                elif line["status"] == "no_price":
                    # Lack of a barcode/feed differs from a query with no verified offer.
                    linked = bool(links.get(line.get("variant_id", "")))
                    line["barcode_linked"] = linked
                    line["feed_configured"] = bool(url)
                    line["price_reason"] = (
                        "no_verified_offer" if linked or url else "no_confirmed_source"
                    )
                elif line["status"] == "unknown":
                    line["price_reason"] = "unknown_product"
                result.append({"name": name, **line})
            return result
        except Exception as err:
            raise UpdateFailed(f"Einkaufsliste konnte nicht aktualisiert werden: {err}") from err
