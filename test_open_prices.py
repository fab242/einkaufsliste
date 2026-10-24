"""Tests for EAN-linked Open Prices parser; no live network needed."""
import importlib
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone


def load_parser():
    root = pathlib.Path(__file__).resolve().parent / "custom_components"
    for name, location in (("custom_components", root),
                           ("custom_components.einkaufsliste", root / "einkaufsliste")):
        if name not in sys.modules:
            pkg = types.ModuleType(name)
            pkg.__path__ = [str(location)]
            sys.modules[name] = pkg
    return importlib.import_module("custom_components.einkaufsliste.open_prices")


class OpenPricesTests(unittest.TestCase):
    def test_ean_check_digit(self):
        parser = load_parser()
        self.assertTrue(parser.valid_ean("4006381333931"))
        self.assertFalse(parser.valid_ean("4006381333932"))
        self.assertFalse(parser.valid_ean("123"))

    def test_exact_barcode_and_retailer_and_evidence(self):
        parser = load_parser()
        now = datetime.now(timezone.utc).date()
        row = dict(id=123, product_code="4006381333931", type="PRODUCT",
                   currency="EUR", date=now.isoformat(), price=2.59,
                   proof_id=1, location_id=2, product={"product_name": "Test",
                   "product_quantity": 500, "product_quantity_unit": "g"},
                   location={"osm_brand": "Kaufland", "osm_address_country_code": "DE"})
        items = [row, {**row, "product_code": "4006381333932"},
                 {**row, "location": {"osm_brand": "Andere", "osm_address_country_code": "DE"}},
                 {**row, "proof_id": None}]
        result = parser.parse_open_prices({"items": items}, barcode="4006381333931",
                  variant_id="chicken.raw.fillet", markets=("kaufland", "dm"), today=now)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].market, "kaufland")
        self.assertEqual(result[0].variant_id, "chicken.raw.fillet")

    def test_empty_invalid_response_safe(self):
        parser = load_parser()
        self.assertEqual(parser.parse_open_prices({}, barcode="4006381333931",
            variant_id="chicken.raw.fillet", markets=("dm",)), [])


if __name__ == "__main__":
    unittest.main()
