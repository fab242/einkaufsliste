"""Pure offline tests: Parse.bot Kaufland mapping never invents a product link."""
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from test_ha_price_feed import import_pure_module


def parse_module():
    import importlib
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.kaufland_parsebot")


STORE = "DE5233"
TODAY = date(2026, 10, 25)
NOW = datetime(2026, 10, 25, 12, tzinfo=timezone.utc)


def payload(*rows, store=STORE):
    return {"status": "success", "data": {
        "store_id": store, "products": list(rows), "total": len(rows)}}


def item(**changes):
    base = dict(id="ART.330028_KAV.3705351", kl_nr="01192993",
                name="GEFLÜGELHOF LUTHERSBORN", subtitle="Frische Eier",
                price=3.39, unit="je 10-St.-Packg.",
                valid_from="2026-10-25", valid_to="2026-10-31")
    base.update(changes)
    return base


class ParsebotTests(unittest.TestCase):
    def test_store_and_envelope_validated(self):
        module = parse_module()
        self.assertTrue(module.valid_store_id(STORE))
        self.assertFalse(module.valid_store_id("DE5233?x=1"))
        with self.assertRaises(ValueError):
            module.parse_promotions(payload(item(), store="DE4200"), STORE, today=TODAY)
        with self.assertRaises(ValueError):
            module.parse_promotions({"status": "error"}, STORE, today=TODAY)

    def test_exact_pack_price(self):
        p = parse_module().parse_promotions(payload(item()), STORE, today=TODAY)
        self.assertEqual(len(p), 1)
        self.assertEqual((p[0].quantity, p[0].unit), (Decimal(10), "stück"))
        self.assertEqual(p[0].price_eur, Decimal("3.39"))

    def test_expired_future_and_price_range(self):
        p = parse_module().parse_promotions(payload(
            item(valid_to="2026-10-24"),
            item(valid_from="2026-10-26"),
            item(unit="je 90 - 180-g-Packg."),
            item(price="-1"),
            item(price=float("nan")),
        ), STORE, today=TODAY)
        self.assertEqual(p, [])

    def test_units(self):
        module = parse_module()
        for label, amount, unit in (
            ("je 250-g-Packg.", "250", "g"),
            ("je kg", "1000", "g"),
            ("je 100 g", "100", "g"),
            ("je 1,5-l-Fl.", "1500", "ml"),
            ("je 8 St. = 560-g-Beutel", "560", "g"),
            ("je Stück", "1", "stück"),
        ):
            with self.subTest(label=label):
                self.assertEqual(module._quantity(label), (Decimal(amount), unit))

    def test_manual_link_required_and_unique(self):
        module = parse_module()
        p = module.parse_promotions(payload(item()), STORE, today=TODAY)
        offers, data = module.linked_offers(p, {}, NOW)
        self.assertEqual((offers, data), ([], {}))
        offers, data = module.linked_offers(p, {"eggs.ten": "01192993"}, NOW)
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].variant_id, "eggs.ten")
        self.assertEqual(data["eggs.ten"].valid_to, date(2026, 10, 31))
        p2 = module.parse_promotions(payload(item(), item(id="ART.OTHER")), STORE, today=TODAY)
        self.assertFalse(module.linked_offers(p2, {"eggs.ten": "01192993"}, NOW)[0])

    def test_no_wrong_product_or_store_auto_link(self):
        module = parse_module()
        p = module.parse_promotions(payload(item()), STORE, today=TODAY)
        offers, _ = module.linked_offers(p, {"eggs.ten": "00000000"}, NOW)
        self.assertEqual(offers, [])
        self.assertTrue(module.SOURCE_URL.startswith("https://"))


if __name__ == "__main__":
    unittest.main()
