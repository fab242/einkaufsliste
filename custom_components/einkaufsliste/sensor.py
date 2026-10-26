"""Summary sensor exposing line-item prices and clarification candidates."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_FEED, CONF_PARSEBOT_KEY, CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE,
    CONF_TODO,
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([EinkaufslistePricesSensor(entry.runtime_data)])


class EinkaufslistePricesSensor(CoordinatorEntity, SensorEntity):
    _attr_name = "Einkaufsliste Preisübersicht"
    _attr_icon = "mdi:cart-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_priced_items"

    @property
    def native_value(self):
        return sum(item["status"] == "priced" for item in (self.coordinator.data or []))

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or []
        return {
            "markets": list(self.coordinator.markets()),
            "todo_entity": self.coordinator.entry.options.get(
                CONF_TODO, self.coordinator.entry.data[CONF_TODO]),
            "entry_id": self.coordinator.entry.entry_id,
            "items": data,
            "kaufland_store_id": self.coordinator.entry.options.get(
                CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE),
            "kaufland_api_configured": bool(
                self.coordinator.entry.options.get(CONF_PARSEBOT_KEY)),
            "kaufland_offer_count": len(self.coordinator.kaufland_promotions),
            "kaufland_last_checked": (
                self.coordinator.kaufland_last_checked.isoformat()
                if self.coordinator.kaufland_last_checked else None),
            "kaufland_fetch_error": self.coordinator.kaufland_fetch_error,
            "kaufland_article_links_count": len(
                self.coordinator.store.data.get("kaufland_offer_links", {})),
            "priced_count": sum(x["status"] == "priced" for x in data),
            "ambiguous_count": sum(x["status"] == "ambiguous" for x in data),
            "unknown_count": sum(x["status"] == "unknown" for x in data),
            "no_price_count": sum(x["status"] == "no_price" for x in data),
            "barcode_links_count": len(
                self.coordinator.store.data.get("barcode_links", {})
            ),
            "local_receipt_price_count": len(
                self.coordinator.store.data.get("receipt_prices", [])
            ),
            "feed_configured": bool(self.coordinator.entry.options.get(
                CONF_FEED, self.coordinator.entry.data.get(CONF_FEED, "")
            )),
            "missing_count": sum(x["status"] in ("unknown", "no_price", "incomparable")
                                 for x in data),
        }
