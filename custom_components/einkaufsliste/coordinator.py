"""Home Assistant polling coordinator; never changes shopping-list items."""
import logging
from datetime import datetime, timezone
from datetime import timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN, CONF_TODO, CONF_MARKETS, CONF_FEED,
    CONF_PARSEBOT_KEY, CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE,
)
from .price_feed import parse_offers
from .product_catalog import DEFAULT_CATALOG, normalize
from .shopping_planner import choose_offer
from .shopping_planner import choose_markets
from .product_selection import (
    MARKET_NAMES, search_offers, selected_price_line,
)
from .open_prices import fetch_open_prices
from .dm_mcp import fetch_dm_mcp
from .kaufland_parsebot import (
    fetch_promotions, parse_promotions, linked_offers,
    SOURCE_URL as KAUFLAND_SOURCE_URL,
)

_LOGGER = logging.getLogger(__name__)


class EinkaufslisteCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, store):
        super().__init__(hass, _LOGGER, name=DOMAIN,
                         update_interval=timedelta(minutes=30), config_entry=entry)
        self.entry = entry
        self.store = store
        self.kaufland_promotions = []
        self.kaufland_last_checked = None
        self.kaufland_fetch_error = False
        self._kaufland_attempted_at = None
        self._kaufland_payload = None

    def markets(self):
        return choose_markets(self.entry.options.get(
            CONF_MARKETS, self.entry.data[CONF_MARKETS]))

    async def _get_kaufland_offers(self, session, selected_markets):
        secret = self.entry.options.get(CONF_PARSEBOT_KEY, "")
        store_id = self.entry.options.get(CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE)
        if "kaufland" not in selected_markets or not secret:
            self.kaufland_promotions = []
            self.kaufland_fetch_error = False
            return [], {}

        now = datetime.now(timezone.utc)
        needs_update = (
            self.kaufland_last_checked is None
            or now - self.kaufland_last_checked >= timedelta(hours=24)
        )
        can_retry = (
            self._kaufland_attempted_at is None
            or now - self._kaufland_attempted_at >= timedelta(hours=1)
        )
        if needs_update and can_retry:
            self._kaufland_attempted_at = now
            try:
                payload = await fetch_promotions(session, secret, store_id)
                # Do not mark a call successful until the store data is valid.
                parse_promotions(
                    payload, store_id,
                    today=now.astimezone(ZoneInfo(self.hass.config.time_zone)).date(),
                )
                self._kaufland_payload = payload
                self.kaufland_last_checked = now
                self.kaufland_fetch_error = False
            except Exception:
                # Never print exception text: HTTP exceptions can contain URLs.
                self.kaufland_fetch_error = True
                _LOGGER.warning("Kaufland Parse.bot-Abfrage fehlgeschlagen")

        fresh = (
            self.kaufland_last_checked is not None
            and now - self.kaufland_last_checked < timedelta(hours=24)
        )
        if not fresh or self._kaufland_payload is None:
            self.kaufland_promotions = []
            return [], {}

        try:
            self.kaufland_promotions = parse_promotions(
                self._kaufland_payload, store_id,
                today=now.astimezone(ZoneInfo(self.hass.config.time_zone)).date(),
            )
        except ValueError:
            self.kaufland_promotions = []
            self.kaufland_fetch_error = True
            return [], {}
        stored = self.store.data.get("kaufland_offer_links", {})
        if not isinstance(stored, dict):
            return [], {}
        return linked_offers(self.kaufland_promotions, stored,
                             self.kaufland_last_checked)

    def _matching_kaufland_candidates(self, product_name):
        """Display candidate deals, never auto-select one as product price."""
        needle = normalize(product_name)
        if len(needle) < 3:
            return []
        matches = []
        for promotion in self.kaufland_promotions:
            if needle not in normalize(promotion.article_name):
                continue
            matches.append({
                "article_no": promotion.article_no,
                "article_name": promotion.article_name,
                "price_eur": str(promotion.price_eur),
                "unit": promotion.price_label,
                "valid_to": promotion.valid_to.isoformat(),
            })
            if len(matches) >= 12:
                break
        return matches

    def search_market_offers(self, market, query):
        """Search the cached valid promotions only. No paid API request."""
        if market not in MARKET_NAMES:
            raise ValueError("Unbekannter Markt")
        if market != "kaufland":
            return {"market": market, "status": "not_connected", "offers": []}
        if "kaufland" not in self.markets():
            return {"market": market, "status": "disabled", "offers": []}
        if not self.entry.options.get(CONF_PARSEBOT_KEY):
            return {"market": market, "status": "not_configured", "offers": []}
        if self.kaufland_fetch_error and not self.kaufland_promotions:
            return {"market": market, "status": "unavailable", "offers": []}
        return {
            "market": market,
            "status": "available",
            "offers": search_offers(self.kaufland_promotions, query),
        }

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
            kaufland_offers, kaufland_details = await self._get_kaufland_offers(
                session, selected_markets)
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
            product_selections = self.store.data.get("product_selections", {})
            if not isinstance(product_selections, dict):
                product_selections = {}
            for item in items[:250]:
                if not isinstance(item, dict) or item.get("status") == "completed":
                    continue
                name = item.get("summary")
                if not isinstance(name, str) or not name.strip():
                    continue
                # An explicit per-item market/article choice outranks the
                # legacy generic-variant matcher. It also works for arbitrary
                # list names not covered by the static product catalogue.
                explicit = product_selections.get(normalize(name))
                if explicit is not None:
                    line = selected_price_line(explicit, self.kaufland_promotions)
                    if line["status"] == "priced" and self.kaufland_last_checked:
                        line["observed_at"] = self.kaufland_last_checked.isoformat()
                    result.append({"name": name, **line})
                    continue
                choice = self.store.data.get("choices", {}).get(normalize(name))
                line = choose_offer(name, (*offers, *dm_offers), selected_markets,
                                    preferred_id=choice, catalog=DEFAULT_CATALOG)
                # The Kaufland cache is good for 24h; other sources retain
                # their existing 12h freshness rule.
                if kaufland_offers:
                    market_line = choose_offer(
                        name, kaufland_offers, selected_markets,
                        preferred_id=choice, catalog=DEFAULT_CATALOG,
                        max_age=timedelta(hours=24))
                    if market_line["status"] == "priced":
                        if (line["status"] == "no_price" or
                                (line["status"] == "priced" and
                                 line["unit"] == market_line["unit"] and
                                 float(market_line["price_per_unit"])
                                 < float(line["price_per_unit"]))):
                            line = market_line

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
                if (line["status"] == "priced"
                        and line.get("source") == KAUFLAND_SOURCE_URL):
                    detail = kaufland_details.get(line.get("variant_id"))
                    if detail is not None:
                        line["price_origin"] = "parsebot_store_promotion"
                        line["valid_to"] = detail.valid_to.isoformat()
                        line["price_unit_label"] = detail.price_label
                        line["kaufland_article_no"] = detail.article_no
                        line["price_warning"] = (
                            "Filialaktion laut Parse.bot, kein bestätigter Kassenpreis"
                        )
                if line["status"] == "priced" and "price_origin" not in line:
                    source_host = urlsplit(line.get("source", "")).hostname
                    line["price_origin"] = (
                        "dm_official_catalogue" if line.get("market") == "dm"
                        and source_host in {"www.dm.de", "dm.de"}
                        else "verified_feed"
                    )
                elif line["status"] == "no_price":
                    # Lack of a barcode/feed differs from a query with no verified offer.
                    linked = bool(
                        links.get(line.get("variant_id", "")) or
                        self.store.data.get("kaufland_offer_links", {}).get(
                            line.get("variant_id", ""))
                    )
                    line["barcode_linked"] = linked
                    line["feed_configured"] = bool(url)
                    line["price_reason"] = (
                        "no_verified_offer" if linked or url else
                        "no_kaufland_link" if "kaufland" in selected_markets
                        and bool(self.entry.options.get(CONF_PARSEBOT_KEY))
                        else "no_confirmed_source"
                    )
                    if "kaufland" in selected_markets and self.kaufland_promotions:
                        line["kaufland_candidates"] = (
                            self._matching_kaufland_candidates(name)
                        )
                elif line["status"] == "unknown":
                    line["price_reason"] = "unknown_product"
                result.append({"name": name, **line})
            return result
        except Exception as err:
            raise UpdateFailed(f"Einkaufsliste konnte nicht aktualisiert werden: {err}") from err
