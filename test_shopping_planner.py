import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from shopping_planner import Offer, choose_markets, choose_offer
from shopping_preferences import ShoppingPreferences
from home_assistant_adapter import plan_todo_items

NOW = datetime(2026, 10, 24, 12, tzinfo=timezone.utc)


def offer(market="dm", variant="chicken.raw.fillet", price="3.00",
          quantity="500", unit="g", age=0):
    return Offer(market, variant, "Testartikel", Decimal(price),
                 Decimal(quantity), unit, NOW - timedelta(hours=age),
                 "https://example.test/verified")


class ShoppingPlannerTests(unittest.TestCase):
    def test_only_one_or_two_markets(self):
        self.assertEqual(choose_markets(["DM", "Kaufland"]), ("dm", "kaufland"))
        for markets in ([], ["dm", "dm"], ["dm", "aldi", "kaufland"], ["other"]):
            with self.subTest(markets=markets), self.assertRaises(ValueError):
                choose_markets(markets)

    def test_price_comparison_uses_only_selected_markets(self):
        result = choose_offer("Hähnchenbrustfilet",
                              [offer("dm", price="3.00"),
                               offer("kaufland", price="2.00"),
                               offer("aldi", price="0.50")],
                              ["dm", "kaufland"], now=NOW)
        self.assertEqual(result["market"], "kaufland")
        self.assertEqual(result["price_eur"], "2.00")

    def test_no_cross_variant_comparison(self):
        result = choose_offer("Hähnchenbrustfilet",
                              [offer(variant="chicken.cold.cuts", price="0.10")],
                              ["dm"], now=NOW)
        self.assertEqual(result["status"], "no_price")

    def test_ambiguous_product_is_not_assigned(self):
        self.assertEqual(choose_offer("Hähnchenbrust", [offer()], ["dm"], now=NOW)["status"],
                         "ambiguous")

    def test_preference_does_not_override_explicit_variant(self):
        result = choose_offer("Hähnchenbrustfilet",
                              [offer()], ["dm"], now=NOW,
                              preferred_id="chicken.cold.cuts")
        self.assertEqual(result["status"], "priced")

    def test_stale_prices_are_excluded(self):
        self.assertEqual(choose_offer("Hähnchenbrustfilet",
                                      [offer(age=13)], ["dm"], now=NOW)["status"],
                         "no_price")

    def test_incompatible_units_cannot_be_compared(self):
        result = choose_offer("Hähnchenbrustfilet",
                              [offer(unit="g"), offer("kaufland", unit="stück")],
                              ["dm", "kaufland"], now=NOW)
        self.assertEqual(result["status"], "incomparable")

    def test_cheapest_unit_price(self):
        result = choose_offer("Hähnchenbrustfilet",
                              [offer("dm", price="3.00", quantity="500"),
                               offer("aldi", price="4.50", quantity="1000")],
                              ["dm", "aldi"], now=NOW)
        self.assertEqual(result["market"], "aldi")

    def test_prefs_persist_and_validate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs.json"
            prefs = ShoppingPreferences(path)
            prefs.set_markets(["dm", "kaufland"])
            prefs.learn("Hähnchenbrust", "chicken.raw.fillet")
            saved = ShoppingPreferences(path)
            self.assertEqual(saved.markets, ("dm", "kaufland"))
            self.assertEqual(saved.resolve("Hähnchenbrust").candidates[0].id,
                             "chicken.raw.fillet")
            with self.assertRaises(ValueError):
                saved.learn("Hähnchenbrust", "cheese.gouda.block")

    def test_ha_todo_adapter(self):
        with tempfile.TemporaryDirectory() as folder:
            prefs = ShoppingPreferences(Path(folder) / "prefs.json")
            prefs.set_markets(["dm"])
            response = {"todo.einkauf": {"items": [
                {"summary": "Hähnchenbrustfilet", "status": "needs_action"},
                {"summary": "Gouda", "status": "needs_action"},
                {"summary": "Erledigt", "status": "completed"}]}}
            result = plan_todo_items(response, "todo.einkauf",
                                     [Offer("dm", "chicken.raw.fillet", "Testartikel", Decimal("3.00"), Decimal("500"), "g", datetime.now(timezone.utc), "https://example.test/verified")], prefs)
            self.assertEqual(len(result), 2)
            self.assertEqual(result[0]["status"], "priced")
            self.assertEqual(result[1]["status"], "ambiguous")


if __name__ == "__main__":
    unittest.main()
