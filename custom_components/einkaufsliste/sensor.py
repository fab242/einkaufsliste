"""Summary sensor exposing line-item prices and clarification candidates."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_FEED, CONF_PARSEBOT_KEY, CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE,
    CONF_TODO,
    SENSOR_RECEIPT_PENDING,
    ATTR_RECEIPT_ITEMS, ATTR_RECEIPT_BON_DATE, ATTR_RECEIPT_BON_STORE,
    ATTR_RECEIPT_FINGERPRINT, ATTR_RECEIPT_IMPORTED_AT,
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        EinkaufslistePricesSensor(entry.runtime_data),
        ReceiptPendingSensor(entry),
    ])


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


class ReceiptPendingSensor(SensorEntity):
    """Sensor showing unconfirmed receipt positions waiting for EAN confirmation."""

    _attr_name = "Einkaufsliste Bon ausstehend"
    _attr_icon = "mdi:receipt-clock-outline"
    _attr_native_unit_of_measurement = "Positionen"

    def __init__(self, entry):
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{SENSOR_RECEIPT_PENDING}"
        self._pending: dict = {}  # ephemeral parsed bon positions; no raw PDF

    @property
    def native_value(self) -> int:
        """Total number of unconfirmed line items across all pending receipts."""
        return sum(len(v.get("items", [])) for v in self._pending.values())

    @property
    def extra_state_attributes(self) -> dict:
        receipts = []
        for fp, data in self._pending.items():
            receipts.append({
                ATTR_RECEIPT_FINGERPRINT: fp,
                ATTR_RECEIPT_BON_DATE: data.get("bon_date"),
                ATTR_RECEIPT_BON_STORE: data.get("bon_store"),
                ATTR_RECEIPT_IMPORTED_AT: data.get("imported_at"),
                ATTR_RECEIPT_ITEMS: data.get("items", []),
                "manual_price_required": bool(data.get("manual_price_required")),
            })
        return {
            "pending_receipts": receipts,
            "entry_id": self._entry.entry_id,
        }

    def set_pending(self, fingerprint: str, bon_date: str, bon_store: str,
                    imported_at: str, items: list, manual_price_required=False) -> None:
        """Store parsed receipt items waiting for manual EAN confirmation."""
        self._pending[fingerprint] = {
            "bon_date": bon_date,
            "bon_store": bon_store,
            "imported_at": imported_at,
            "items": items,
            "manual_price_required": manual_price_required,
        }
        self.async_write_ha_state()

    def clear_pending(self, fingerprint: str) -> None:
        """Remove a confirmed or discarded receipt."""
        self._pending.pop(fingerprint, None)
        self.async_write_ha_state()

    def clear_all_pending(self) -> int:
        """Drop every pending receipt (used by the explicit price reset)."""
        count = len(self._pending)
        self._pending.clear()
        self.async_write_ha_state()
        return count
