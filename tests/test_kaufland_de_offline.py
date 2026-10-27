"""Standard-library offline regression tests; no account, API or HA access."""
import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "custom_components/einkaufsliste/kaufland_de_offline.py"
spec = importlib.util.spec_from_file_location("kaufland_de_offline", MODULE)
parser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parser)
SECRET = b"synthetic-test-key-only-never-use-in-production"


def receipt(**changes):
    item = {"name": "Testprodukt", "quantity": 2, "quantityUnit": "ST",
            "unitPrice": 125, "total": 250, "gtin": "4066447319637"}
    row = {"id": "synthetic_0001", "country": "DE", "currency": "EUR",
           "date": "2026-10-26", "positions": [item], "refundPositions": []}
    row.update(changes)
    return {"transactions": [row]}


class OfflineReceiptTests(unittest.TestCase):
    def parse(self, payload, **kwargs):
        return parser.parse_synthetic(payload, secret=SECRET, **kwargs)

    def test_safe_undiscounted_price_and_duplicate_key(self):
        previews, keys = self.parse(receipt())
        self.assertEqual(len(previews), 1)
        self.assertEqual(previews[0]["items"][0]["unit_price_eur"], "1.25")
        self.assertTrue(previews[0]["items"][0]["eligible_for_automatic_price"])
        self.assertEqual(len(keys), 1)
        self.assertNotIn("synthetic_0001", str(previews))
        self.assertEqual(self.parse(receipt(), known_keys=keys)[0], [])

    def test_discount_and_refund_require_review(self):
        for change in ({"saving": 10}, {"refundPositions": [{"name": "Return"}]}):
            with self.subTest(change=change):
                preview, _ = self.parse(receipt(**change))
                self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_fail_closed_envelope_country_currency(self):
        for change in ({"country": "PL"}, {"currency": "PLN"},
                       {"date": "2099-01-01"}, {"date": "2026-02-31"},
                       {"id": "../../private"}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    self.parse(receipt(**change))

    def test_wrong_amount_and_quantities(self):
        for item_change in ({"total": 251}, {"unitPrice": 1.5}, {"quantity": 1.5},
                            {"quantity": True}, {"quantityUnit": "kg"}):
            with self.subTest(change=item_change):
                item = dict(receipt()["transactions"][0]["positions"][0], **item_change)
                with self.assertRaises(ValueError):
                    self.parse(receipt(positions=[item]))

    def test_missing_ean_not_automatically_eligible(self):
        item = dict(receipt()["transactions"][0]["positions"][0], gtin=None)
        preview, _ = self.parse(receipt(positions=[item]))
        self.assertIsNone(preview[0]["items"][0]["ean"])
        self.assertFalse(preview[0]["items"][0]["eligible_for_automatic_price"])

    def test_duplicates_and_bounded_input(self):
        r = receipt()["transactions"][0]
        with self.assertRaises(ValueError):
            self.parse({"transactions": [r, r]})
        with self.assertRaises(ValueError):
            self.parse({"transactions": [r] * 21})
        with self.assertRaises(ValueError):
            self.parse(receipt(positions=[r["positions"][0]] * 76))

    def test_invalid_secret_and_known_keys(self):
        with self.assertRaises(ValueError):
            parser.duplicate_key("synthetic_0001", secret=b"short")
        with self.assertRaises(ValueError):
            self.parse(receipt(), known_keys=frozenset({"invalid"}))

    def test_fails_closed_no_network_entrypoint(self):
        self.assertFalse(hasattr(parser, "fetch"))
        self.assertFalse(hasattr(parser, "login"))
        self.assertFalse(hasattr(parser, "sync"))


if __name__ == "__main__":
    unittest.main()
