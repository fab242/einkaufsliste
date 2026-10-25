"""UI configuration of Einkaufsliste."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import (
    CONF_TODO, CONF_MARKETS, CONF_FEED, DEFAULT_MARKETS, DOMAIN,
    CONF_PARSEBOT_KEY, CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE,
)
from .kaufland_parsebot import valid_store_id
from .shopping_planner import choose_markets
from .price_feed import validate_feed_url


def _markets(value: str) -> list[str]:
    return list(choose_markets(v.strip() for v in value.split(",")))


def _schema(defaults: dict, include_todo: bool) -> vol.Schema:
    fields = {}
    if include_todo:
        fields[vol.Required(CONF_TODO)] = selector.EntitySelector(
            selector.EntitySelectorConfig(domain="todo")
        )
    if not include_todo:
        fields[vol.Required(CONF_TODO, default=defaults.get(
            CONF_TODO, "todo.wocheneinkauf"))] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain="todo"))
    fields[vol.Required(CONF_MARKETS, default=",".join(defaults.get(CONF_MARKETS, DEFAULT_MARKETS)))] = str
    fields[vol.Optional(CONF_FEED, default=defaults.get(CONF_FEED, ""))] = str
    if not include_todo:
        fields[vol.Required(CONF_KAUFLAND_STORE, default=defaults.get(
            CONF_KAUFLAND_STORE, DEFAULT_KAUFLAND_STORE))] = str
        # The saved key is never pre-filled into the form.
        fields[vol.Optional(CONF_PARSEBOT_KEY)] = selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
    return vol.Schema(fields)


def _validate(data: dict, include_todo: bool) -> tuple[dict, dict]:
    errors = {}
    values = dict(data)
    if (not isinstance(values.get(CONF_TODO), str)
                         or not values[CONF_TODO].startswith("todo.")):
        errors[CONF_TODO] = "invalid_todo"
    try:
        values[CONF_MARKETS] = _markets(values[CONF_MARKETS])
    except (KeyError, ValueError, AttributeError):
        errors[CONF_MARKETS] = "invalid_markets"
    try:
        values[CONF_FEED] = validate_feed_url(values.get(CONF_FEED, ""))
    except ValueError:
        errors[CONF_FEED] = "invalid_feed"
    if not include_todo:
        if not valid_store_id(values.get(CONF_KAUFLAND_STORE)):
            errors[CONF_KAUFLAND_STORE] = "invalid_store"
        secret = values.get(CONF_PARSEBOT_KEY)
        if secret is not None:
            if not isinstance(secret, str):
                errors[CONF_PARSEBOT_KEY] = "invalid_key"
            elif secret.strip():
                values[CONF_PARSEBOT_KEY] = secret.strip()
            else:
                values.pop(CONF_PARSEBOT_KEY, None)
    return values, errors


class EinkaufslisteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            values, errors = _validate(user_input, True)
            if not errors.get(CONF_TODO) and self.hass.states.get(values[CONF_TODO]) is None:
                errors[CONF_TODO] = "invalid_todo"
            if not errors:
                await self.async_set_unique_id(values[CONF_TODO])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Preisvergleich " + values[CONF_TODO],
                                               data=values)
            return self.async_show_form(step_id="user", data_schema=_schema(user_input, True),
                                        errors=errors)
        return self.async_show_form(step_id="user", data_schema=_schema({}, True))

    @staticmethod
    def async_get_options_flow(config_entry):
        return EinkaufslisteOptionsFlow()


class EinkaufslisteOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            values, errors = _validate(user_input, False)
            if not errors:
                # Empty input preserves the existing secret; never echo it.
                if CONF_PARSEBOT_KEY not in values:
                    old_key = self.config_entry.options.get(CONF_PARSEBOT_KEY)
                    if old_key:
                        values[CONF_PARSEBOT_KEY] = old_key
                return self.async_create_entry(title="", data=values)
            return self.async_show_form(step_id="init", data_schema=_schema(user_input, False),
                                        errors=errors)
        return self.async_show_form(step_id="init", data_schema=_schema(
            {**self.config_entry.data, **self.config_entry.options}, False))
