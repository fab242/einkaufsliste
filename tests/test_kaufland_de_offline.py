"""Offline-only regression tests for synthetic German Kaufland receipt validation."""
import importlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/einkaufsliste"
package = types.ModuleType("kaufland_fixture")
package.__path__ = [str(ROOT)]
sys.modules.setdefault("kaufland_fixture", package)
parser = importlib.import_module("kaufland_fixture.kaufland_de_offline")
ledger = importlib.import_module("kaufland_fixture.kaufland_de_ledger")
SECRET = b"synthetic-test-key-only-never-use-in-production"
PRODUCTS = {"4066447319637": {"variant_id": "test_500g", "pack_quantity": 500, "pack_unit": "g"}}


def position(**changes):
    item = {"name": "Synthetisches Testprodukt", "quantity": 2, "quantityUnit": "ST",
            "unitPrice": 125, "total": 250, "gtin": "4066447319637",
            "package": {"quantity": 500, "unit": "g"}}
    item.update(changes)
    return item


def receipt(**changes):
    row = {"id": "synthetic_0001", "country": "DE", "currency": "EUR",
           "date": "2026-10-26", "positions": [position()],
           "refundPositions": [], "sum": 250}
    row.update(changes)
    return {"transactions": [row]}


class OfflineReceiptTests(unittest.TestCase):
    def parse(self, payload, **kwargs):
        kwargs.setdefault("verified_products", PRODUCTS)
        return parser.parse_synthetic(payload, secret=SECRET, **kwargs)

    def test_exact_safe_variant_and_duplicate_key(self):
        previews, keys = self.parse(receipt())
        self.assertEqual(len(previews), 1)
        self.assertTrue(previews[0]["reconciled"])
        self.assertEqual(previews[0]["receipt_total_eur"], "2.50")
        item = previews[0]["items"][0]
        self.assertEqual(item["unit_price_eur"], "1.25")
        self.assertEqual(item["verified_variant_id"], "test_500g")
        self.assertTrue(item["eligible_for_automatic_price"])
        self.assertEqual(len(keys), 1)
        self.assertNotIn("synthetic_0001", str(previews))
        self.assertEqual(self.parse(receipt(), known_keys=keys)[0], [])

    def test_legacy_no_receipt_total_remains_preview_only(self):
        row = receipt()["transactions"][0]
        row.pop("sum")
        preview, _ = self.parse({"transactions": [row]})
        self.assertFalse(preview[0]["reconciled"])
        self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_missing_mismatched_or_untrusted_package_not_eligible(self):
        for item_update, catalog in (
            ({"package": None}, PRODUCTS),
            ({"package": {"quantity": 450, "unit": "g"}}, PRODUCTS),
            ({}, {}),
            ({"gtin": None}, PRODUCTS),
        ):
            with self.subTest(update=item_update, catalog=catalog):
                preview, _ = self.parse(receipt(positions=[position(**item_update)]),
                                        verified_products=catalog)
                self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_discount_reconciles_but_requires_review(self):
        scenarios = (
            receipt(positions=[position(total=230, discounts=[{"amount": 20}])],
                    saving=20, sum=230),
            receipt(discounts=[{"amount": 30}], saving=30, sum=220),
        )
        for data in scenarios:
            with self.subTest(data=data):
                preview, _ = self.parse(data)
                self.assertTrue(preview[0]["reconciled"])
                self.assertTrue(preview[0]["has_discounts"])
                self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_refunds_never_automatic(self):
        preview, _ = self.parse(receipt(refundPositions=[{"name": "Unknown return"}]))
        self.assertFalse(preview[0]["reconciled"])
        self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])
        preview, _ = self.parse(receipt(
            refundPositions=[{"name": "Return", "quantity": 1, "quantityUnit": "ST",
                              "unitPrice": 50, "total": 50}],
            sum=200))
        self.assertTrue(preview[0]["reconciled"])
        self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_mismatched_totals_and_discount_fields_fail_closed(self):
        cases = (
            receipt(sum=249),
            receipt(discounts=[{"amount": 30}], saving=30, sum=250),
            receipt(positions=[position(total=230, discounts=[{"amount": 20}])],
                    saving=20, sum=250),
            receipt(discounts=[{"amount": 0}], sum=250),
            receipt(discounts=[{"value": 12}], sum=250),
            receipt(discounts="20", sum=250),
        )
        for data in cases:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    self.parse(data)

    def test_ambiguous_saving_or_new_fields_cannot_pass(self):
        for changes in ({"saving": 20}, {"deposit": 30}, {"coupon_value": 20}):
            with self.subTest(change=changes):
                preview, _ = self.parse(receipt(**changes))
                self.assertFalse(preview[0]["reconciled"])
                self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_reject_invalid_data_and_country(self):
        for change in ({"country": "PL"}, {"currency": "PLN"},
                       {"date": "2099-01-01"}, {"date": "2026-02-31"},
                       {"id": "../../private"}, {"sum": True}, {"sum": -1}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    self.parse(receipt(**change))
        for update in ({"total": 251}, {"unitPrice": 1.5},
                       {"quantity": True}, {"quantityUnit": "kg"},
                       {"package": {"quantity": "500", "unit": "g"}}):
            with self.subTest(update=update):
                with self.assertRaises(ValueError):
                    self.parse(receipt(positions=[position(**update)]))

    def test_duplicate_limits_and_secret(self):
        row = receipt()["transactions"][0]
        for data in ({"transactions": [row, row]},
                     {"transactions": [row] * 21},
                     receipt(positions=[position()] * 76)):
            with self.assertRaises(ValueError):
                self.parse(data)
        with self.assertRaises(ValueError):
            parser.duplicate_key("synthetic_0001", secret=b"short")
        with self.assertRaises(ValueError):
            self.parse(receipt(), known_keys=frozenset({"invalid"}))
        with self.assertRaises(ValueError):
            self.parse(receipt(), verified_products={"123": {"variant_id": "x",
                                "pack_quantity": 500, "pack_unit": "g"}})

    def test_network_entrypoints_absent(self):
        self.assertFalse(hasattr(parser, "fetch"))
        self.assertFalse(hasattr(parser, "login"))
        self.assertFalse(hasattr(parser, "sync"))
        self.assertFalse(hasattr(ledger, "sync"))

    def test_local_persistence_survives_restart_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "local-receipts.sqlite"
            with sqlite3.connect(path, isolation_level=None) as conn:
                ledger.initialize_ledger(conn)
                self.assertTrue(ledger.commit_verified_receipt(
                    conn, receipt()["transactions"][0], secret=SECRET, verified_products=PRODUCTS))
                self.assertFalse(ledger.commit_verified_receipt(
                    conn, receipt()["transactions"][0], secret=SECRET, verified_products=PRODUCTS))
            with sqlite3.connect(path, isolation_level=None) as conn:
                self.assertFalse(ledger.commit_verified_receipt(
                    conn, receipt()["transactions"][0], secret=SECRET, verified_products=PRODUCTS))
                self.assertEqual(conn.execute("SELECT count(*) FROM receipt_keys").fetchone()[0], 1)
                self.assertEqual(conn.execute("SELECT count(*) FROM verified_receipt_prices").fetchone()[0], 1)

    def test_no_partial_writes_on_failure(self):
        with sqlite3.connect(":memory:", isolation_level=None) as conn:
            ledger.initialize_ledger(conn)
            conn.execute("""CREATE TRIGGER fail_second_row BEFORE INSERT ON verified_receipt_prices
                            WHEN NEW.line_index = 1 BEGIN SELECT RAISE(ABORT, 'simulate failure'); END""")
            row = receipt(positions=[position(), position()], sum=500)["transactions"][0]
            with self.assertRaises(sqlite3.IntegrityError):
                ledger.commit_verified_receipt(conn, row, secret=SECRET, verified_products=PRODUCTS)
            self.assertEqual(conn.execute("SELECT count(*) FROM receipt_keys").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM verified_receipt_prices").fetchone()[0], 0)
            conn.execute("DROP TRIGGER fail_second_row")
            self.assertTrue(ledger.commit_verified_receipt(
                conn, row, secret=SECRET, verified_products=PRODUCTS))
            self.assertEqual(conn.execute("SELECT count(*) FROM verified_receipt_prices").fetchone()[0], 2)

    def test_unverified_receipt_cannot_be_stored(self):
        with sqlite3.connect(":memory:", isolation_level=None) as conn:
            ledger.initialize_ledger(conn)
            for row in (receipt(sum=249)["transactions"][0],
                        receipt(saving=20)["transactions"][0],
                        receipt(positions=[position(package=None)])["transactions"][0]):
                with self.subTest(row=row):
                    with self.assertRaises(ValueError):
                        ledger.commit_verified_receipt(
                            conn, row, secret=SECRET, verified_products=PRODUCTS)
            self.assertEqual(conn.execute("SELECT count(*) FROM receipt_keys").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
