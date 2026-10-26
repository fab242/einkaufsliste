"""Offline preview/confirm security tests: no raw PDF, no write before consent."""
import importlib
import json
import unittest
from time import monotonic
from unittest.mock import patch

from test_ha_price_feed import import_pure_module


def adapter():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.kaufland_receipt_import")


def receipts():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.receipt_prices")


DIGEST = "a" * 64
PRODUCT = {"name": "Milch frisch", "quantity": 1, "price_eur": "1.49",
           "line_total_eur": "1.49", "product_code": "", "discounted": False}


def parsed(discount=False):
    item = {**PRODUCT}
    if discount:
        item["price_eur"] = ""
        item["discounted"] = True
    return {"purchased_on": "2026-10-26", "total_eur": "1.49",
            "unallocated_discount_eur": "0.00",
            "requires_price_review": discount, "skipped_lines": 0,
            "products": [item]}


def selection(code="4006381333931", price="1.49"):
    return json.dumps([{"index": 0, "product_code": code, "price_eur": price}])


class ReceiptImportTests(unittest.TestCase):
    def test_prepare_is_read_only_until_explicit_confirmation(self):
        m = adapter()
        session = m.ReceiptImportSession()
        store = {"receipt_prices": [], "item_selections": {"milk": "unchanged"}}
        preview = session.preview(DIGEST, parsed(), [])
        self.assertIsInstance(preview["token"], str)
        self.assertNotIn("sha256", preview)
        self.assertEqual(store["receipt_prices"], [])
        sha, rows = session.prepare_confirmation(preview["token"], selection(), store)
        self.assertEqual(sha, DIGEST)
        self.assertEqual(rows[0]["price_eur"], "1.49")
        self.assertEqual(rows[0]["market"], "kaufland")
        self.assertEqual(store["receipt_prices"], [])
        self.assertEqual(receipts().append_receipts(store, rows), 1)
        store["kaufland_receipt_hashes"] = [sha]
        session.clear()
        with self.assertRaises(ValueError):
            session.preview(DIGEST, parsed(), store["kaufland_receipt_hashes"])
        with self.assertRaises(ValueError):
            session.prepare_confirmation(preview["token"], selection(), store)
        self.assertEqual(store["item_selections"], {"milk": "unchanged"})

    def test_token_expiry_missing_ean_wrong_price_and_unexpected_fields(self):
        session = adapter().ReceiptImportSession()
        preview = session.preview(DIGEST, parsed(), [])
        for bad in (
            selection(code="4006381333932"),
            selection(price="1.99"),
            json.dumps([{"index": 0, "product_code": "4006381333931",
                         "price_eur": "1.49", "customer": "private"}]),
            json.dumps([{"index": 0, "product_code": "4006381333931",
                         "price_eur": "1.49"}] * 2),
            "[]",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                session.prepare_confirmation(preview["token"], bad, {})
        with self.assertRaises(ValueError):
            session.prepare_confirmation("other-token", selection(), {})
        with patch.object(adapter(), "monotonic", return_value=monotonic()+601):
            with self.assertRaises(ValueError):
                session.prepare_confirmation(preview["token"], selection(), {})

    def test_discount_requires_independently_entered_net_price(self):
        session = adapter().ReceiptImportSession()
        preview = session.preview(DIGEST, parsed(discount=True), [])
        with self.assertRaises(ValueError):
            session.prepare_confirmation(preview["token"], selection(price=""), {})
        with self.assertRaises(ValueError):
            session.prepare_confirmation(preview["token"], selection(price="1.50"), {})
        _, rows = session.prepare_confirmation(
            preview["token"], selection(price="1.29"), {})
        self.assertEqual(rows[0]["price_eur"], "1.29")
        self.assertTrue(rows[0]["discounted"])

    def test_missing_pdf_fingerprint_and_overflow_are_rejected(self):
        session = adapter().ReceiptImportSession()
        with self.assertRaises(ValueError):
            session.preview("invalid", parsed(), [])
        with self.assertRaises(ValueError):
            session.preview(DIGEST, {**parsed(), "products": []}, [])
        preview = session.preview(DIGEST, parsed(), [])
        with self.assertRaises(ValueError):
            session.prepare_confirmation(
                preview["token"], selection(),
                {"kaufland_receipt_hashes": ["a" * 64]})
        with self.assertRaises(ValueError):
            session.prepare_confirmation(
                preview["token"], selection(),
                {"kaufland_receipt_hashes": ["b" * 64] * 3000})


if __name__ == "__main__":
    unittest.main()
