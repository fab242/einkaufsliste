"""Constants for Einkaufsliste."""
DOMAIN = "einkaufsliste"
PLATFORMS = ["sensor"]
CONF_TODO = "todo_entity"
CONF_MARKETS = "markets"
CONF_FEED = "offer_feed_url"
DEFAULT_MARKETS = ["dm", "kaufland"]

CONF_PARSEBOT_KEY = "parsebot_key"
CONF_KAUFLAND_STORE = "kaufland_store_id"
DEFAULT_KAUFLAND_STORE = "DE5233"

# Receipt pending sensor
SENSOR_RECEIPT_PENDING = "receipt_pending"
ATTR_RECEIPT_ITEMS = "items"
ATTR_RECEIPT_BON_DATE = "bon_date"
ATTR_RECEIPT_BON_STORE = "bon_store"
ATTR_RECEIPT_FINGERPRINT = "bon_fingerprint"
ATTR_RECEIPT_IMPORTED_AT = "imported_at"
