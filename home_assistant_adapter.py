"""Adapter für Rückgabedaten von Home Assistants todo.get_items.

Kein direkter API-Aufruf: Der Integrationsadapter kann mit HA-Service-Rückgaben
und geprüft importierten Preisangeboten gespeist werden.
"""
from typing import Mapping, Iterable

from product_catalog import DEFAULT_CATALOG
from shopping_planner import Offer, choose_offer
from shopping_preferences import ShoppingPreferences


def plan_todo_items(
    service_response: Mapping,
    todo_entity_id: str,
    offers: Iterable[Offer],
    preferences: ShoppingPreferences,
) -> list[dict]:
    """Home Assistant `todo.get_items` -> Liste aus Status und Markt/Preis.

    Verarbeitet ausschließlich offene Aufgaben und verändert die HA-Liste nicht.
    """
    if not preferences.markets:
        raise ValueError("Zuerst ein oder zwei Märkte auswählen")
    entity = service_response.get(todo_entity_id)
    if not isinstance(entity, dict) or not isinstance(entity.get("items"), list):
        raise ValueError("Ungültige todo.get_items-Antwort")
    known_offers = tuple(offers)
    planned = []
    for item in entity["items"]:
        if not isinstance(item, dict) or item.get("status") == "completed":
            continue
        name = item.get("summary")
        if not isinstance(name, str) or not name.strip():
            continue
        result = choose_offer(name, known_offers, preferences.markets,
                              preferred_id=preferences.product_choices.get(
                                  __import__("product_catalog").normalize(name)),
                              catalog=preferences.catalog)
        planned.append({"name": name, **result})
    return planned
