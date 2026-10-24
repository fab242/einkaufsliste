"""Home Assistant polling coordinator; never changes shopping-list items."""
import logging
from datetime import timedelta

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, CONF_TODO, CONF_MARKETS, CONF_FEED
from .price_feed import parse_offers
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_offer
from .shopping_planner import choose_markets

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
            for item in items[:250]:
                if not isinstance(item, dict) or item.get("status") == "completed":
                    continue
                name = item.get("summary")
                if not isinstance(name, str) or not name.strip():
                    continue
                choice = self.store.data.get("choices", {}).get(normalize(name))
                line = choose_offer(name, offers, self.markets(),
                                    preferred_id=choice, catalog=DEFAULT_CATALOG)
                result.append({"name": name, **line})
            return result
        except Exception as err:
            raise UpdateFailed(f"Einkaufsliste konnte nicht aktualisiert werden: {err}") from err
