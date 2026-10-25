"""Offline contract tests for manual per-item product and market selection."""
import importlib
import unittest
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from test_ha_price_feed import import_pure_module


def picker():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.product_picker")


def sample(article_no="01192993", name="Luthersborn Frische Eier"):
    import_pure_module()
    p = importlib.import_module("custom_components.einkaufsliste.kaufland_parsebot")
    return p.Promotion("ART.1", article_no, name, Decimal("3.39"),
                       Decimal(10), "stück", "je 10-St.-Packg.",
                       date(2026, 10, 25), date(2026, 10, 31))


NOW = datetime(2026, 10, 25, 13, tzinfo=timezone.utc)


class ProductPickerTests(unittest.TestCase):
    def test_search_name_with_price_and_market(self):
        mod = picker()
        rows = mod.catalog_search([sample()], "Eier")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["price_eur"], "3.39")
        self.assertEqual(rows[0]["market"], "kaufland")
        self.assertEqual(mod.catalog_search([sample()], ""), [])
        self.assertEqual(mod.catalog_search([sample()], "Bananen"), [])

    def test_manual_selection_remembers_original_name(self):
        mod = picker()
        selected = mod.validate_selection(
            "Eier", "kaufland", "01192993", [sample()], current_market="kaufland")
        self.assertEqual(selected["article_no"], "01192993")
        self.assertEqual(mod.selection_key(" EIER "), mod.selection_key("Eier"))
        deal = mod.selected_price(selected, [sample()], checked_at=NOW, now=NOW)
        self.assertEqual(deal["price_eur"], "3.39")
        self.assertEqual(deal["market"], "kaufland")

    def test_arbitrary_search_item_can_be_selected(self):
        mod = picker()
        selected = mod.validate_selection(
            "Mein Frühstück", "kaufland", "01192993",
            [sample()], current_market="kaufland")
        self.assertEqual(mod.selected_price(selected, [sample()],
                                           checked_at=NOW, now=NOW)["status"], "priced")

    def test_wrong_or_duplicate_number_is_rejected(self):
        mod = picker()
        for offers, code in (([sample()], "12345678"),
                             ([sample(), sample()], "01192993")):
            with self.subTest(code=code), self.assertRaises(ValueError):
                mod.validate_selection("Eier", "kaufland", code, offers,
                                       current_market="kaufland")

    def test_market_can_change_without_inventing_price(self):
        mod = picker()
        selected = mod.validate_selection("Proteinriegel", "dm", "",
                                          [sample()], current_market="kaufland")
        self.assertEqual(selected, {"market": "dm", "article_no": ""})
        self.assertIsNone(mod.selected_price(selected, [sample()],
                                             checked_at=NOW, now=NOW))
        with self.assertRaises(ValueError):
            mod.validate_selection("Proteinriegel", "dm", "01192993",
                                   [sample()], current_market="kaufland")

    def test_expiration_and_freshness(self):
        mod = picker()
        chosen = {"market": "kaufland", "article_no": "01192993"}
        self.assertIsNone(mod.selected_price(chosen, [sample()],
                            checked_at=NOW - timedelta(hours=25), now=NOW))
        self.assertIsNone(mod.selected_price(chosen, [sample()],
                            checked_at=NOW, now=NOW + timedelta(days=7)))
        self.assertIsNone(mod.selected_price(chosen, [], checked_at=NOW, now=NOW))
        self.assertIsNone(mod.selected_price(chosen, [sample(), sample()],
                                            checked_at=NOW, now=NOW))


if __name__ == "__main__":
    unittest.main()
