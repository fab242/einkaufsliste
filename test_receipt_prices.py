"""Offline tests: import validation, strict identity and private local history."""
import json
import unittest
from datetime import date
from test_ha_price_feed import import_pure_module
import importlib


def receipts():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.receipt_prices")


EXAMPLE = {
    "product_code": "4006381333931", "market": "kaufland",
    "price_eur": "1.49", "purchased_on": "2026-10-25",
}


class ReceiptTests(unittest.TestCase):
    def test_manual_record_and_exact_lookup(self):
        m = receipts()
        record = m.validate_receipt_line(EXAMPLE, today=date(2026, 10, 26))
        state = {"item_selections": {"water": {"other": True}}}
        self.assertEqual(m.append_receipts(state, [record]), 1)
        self.assertEqual(state["item_selections"], {"water": {"other": True}})
        result = m.latest_receipt_price(
            state, product_code=EXAMPLE["product_code"], market="kaufland")
        self.assertEqual(result["price_eur"], "1.49")
        self.assertEqual(result["price_origin"], "personal_receipt_history")
        self.assertIn("historisch", result["price_warning"])
        self.assertEqual(result["observed_date"], "2026-10-25")
        self.assertIsNone(m.latest_receipt_price(
            state, product_code=EXAMPLE["product_code"], market="dm"))
        self.assertIsNone(m.latest_receipt_price(
            state, product_code="4006381333932", market="kaufland"))

    def test_reject_future_invalid_non_ean_price_and_personal_data(self):
        m = receipts()
        for override in (
            {"product_code": "4006381333932"},
            {"purchased_on": "2026-10-27"},
            {"price_eur": "nan"},
            {"price_eur": "0"},
            {"price_eur": "-2"},
            {"price_eur": "3.123"},
            {"price_eur": True},
            {"market": "lidl"},
            {"customer_name": "private"},
            {"store_label": "Test\nPrivate"},
            {"discounted": "false"},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                m.validate_receipt_line({**EXAMPLE, **override},
                                        today=date(2026, 10, 26))

    def test_import_is_all_or_nothing(self):
        m = receipts()
        original = {"receipt_prices": []}
        text = json.dumps([EXAMPLE, {**EXAMPLE, "product_code": "wrong"}])
        with self.assertRaises(ValueError):
            rows = m.parse_receipt_import(text, today=date(2026, 10, 26))
            m.append_receipts(original, rows)
        self.assertEqual(original["receipt_prices"], [])
        rows = m.parse_receipt_import(json.dumps([EXAMPLE]), today=date(2026, 10, 26))
        self.assertEqual(m.append_receipts(original, rows), 1)
        self.assertEqual(len(original["receipt_prices"]), 1)
        with self.assertRaises(ValueError):
            m.parse_receipt_import(json.dumps([EXAMPLE] * 51))

    def test_latest_record_and_discount_label(self):
        m = receipts()
        a = m.validate_receipt_line({**EXAMPLE, "purchased_on": "2026-10-20"},
                                    today=date(2026, 10, 26))
        b = m.validate_receipt_line({**EXAMPLE, "price_eur": "1.29",
                                      "discounted": True},
                                    today=date(2026, 10, 26))
        state = {}
        m.append_receipts(state, [a, b])
        got = m.latest_receipt_price(
            state, product_code=EXAMPLE["product_code"], market="kaufland")
        self.assertEqual(got["price_eur"], "1.29")
        self.assertTrue(got["receipt_discounted"])
        self.assertIn("rabattierter", got["price_warning"])
        history = m.list_receipt_prices(
            state, product_code=EXAMPLE["product_code"], market="kaufland")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["price_eur"], "1.29")
        self.assertEqual(m.list_receipt_prices(
            state, product_code=EXAMPLE["product_code"], market="dm"), [])
        first_id = state["receipt_prices"][0]["id"]
        self.assertTrue(m.remove_receipt(state, first_id))
        self.assertFalse(m.remove_receipt(state, first_id))
        self.assertEqual(len(state["receipt_prices"]), 1)


if __name__ == "__main__":
    unittest.main()
