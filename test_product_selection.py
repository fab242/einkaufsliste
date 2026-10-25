"""Offline regression tests for per-item market selection."""
import importlib
import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from test_ha_price_feed import import_pure_module


def get_modules():
    import_pure_module()
    prefix = "custom_components.einkaufsliste."
    return (importlib.import_module(prefix + "product_selection"),
            importlib.import_module(prefix + "kaufland_parsebot"))


def eggs():
    _, adapter = get_modules()
    return adapter.Promotion(
        offer_id="ART.EGGS", article_no="01192993",
        article_name="Luthersborn Frische Eier 10 Stück",
        price_eur=Decimal("3.39"), quantity=Decimal(10),
        unit="stück", price_label="je 10-St.-Packg.",
        valid_from=date(2026, 10, 25), valid_to=date(2026, 10, 31),
    )


class SelectionTests(unittest.TestCase):
    def test_favorites_and_typed_product_names_match(self):
        lib, _ = get_modules()
        self.assertEqual(lib.selection_key(" Eier "), lib.selection_key("eIER"))
        self.assertEqual(lib.selection_key("Wasser"), "wasser")
        self.assertEqual(lib.selection_key("Proteinriegel"), "proteinriegel")

    def test_product_search_is_a_suggestion_only(self):
        lib, _ = get_modules()
        result = lib.search_offers([eggs()], "Eier")
        self.assertEqual(result[0]["article_no"], "01192993")
        self.assertEqual(result[0]["price_eur"], "3.39")
        self.assertEqual(lib.search_offers([eggs()], "Wasser"), [])

    def test_ambiguous_offers_not_selectable(self):
        lib, _ = get_modules()
        original = eggs()
        duplicate = replace(original, offer_id="ART.OTHER")
        self.assertEqual(lib.search_offers([original, duplicate], "Eier"), [])
        with self.assertRaises(ValueError):
            lib.validate_selection("kaufland", "01192993", [original, duplicate])

    def test_selected_price_only_while_offer_exists(self):
        lib, _ = get_modules()
        selected = lib.validate_selection("kaufland", "01192993", [eggs()])
        self.assertEqual(lib.selected_price_line(selected, [eggs()])["price_eur"], "3.39")
        missing = lib.selected_price_line(selected, [])
        self.assertEqual(missing["status"], "no_price")
        self.assertNotIn("price_eur", missing)
        self.assertEqual(missing["selected_article_no"], "01192993")

    def test_saved_article_invalidated_if_pack_or_name_changes(self):
        lib, _ = get_modules()
        egg = eggs()
        remembered = lib.validate_selection("kaufland", egg.article_no, [egg])
        changed = replace(egg, article_name="Anderer Artikel")
        current = lib.selected_price_line(remembered, [changed])
        self.assertEqual(current["status"], "no_price")
        self.assertEqual(current["price_reason"], "selected_article_changed")
        self.assertNotIn("price_eur", current)
        changed_pack = replace(egg, quantity=Decimal(6))
        self.assertEqual(
            lib.selected_price_line(remembered, [changed_pack])["status"], "no_price")

    def test_market_switch_does_not_invent_prices(self):
        lib, _ = get_modules()
        dm = lib.validate_selection("dm", "", [])
        p = lib.selected_price_line(dm, [eggs()])
        self.assertEqual(p["selected_market"], "dm")
        self.assertNotIn("price_eur", p)
        with self.assertRaises(ValueError):
            lib.validate_selection("dm", "01192993", [eggs()])

    def test_search_is_bounded(self):
        lib, _ = get_modules()
        candidates = [
            replace(eggs(), article_no=f"{i:08d}", article_name=f"Mineralwasser {i}")
            for i in range(100)
        ]
        self.assertEqual(len(lib.search_offers(candidates, "Wasser")), 40)


if __name__ == "__main__":
    unittest.main()
