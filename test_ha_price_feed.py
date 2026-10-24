"""Dependency-free tests of the HA package's pure price parsing logic."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import importlib
import pathlib
import sys
import types
import unittest


def import_pure_module():
    root = pathlib.Path(__file__).resolve().parent / "custom_components"
    if "custom_components" not in sys.modules:
        parent = types.ModuleType("custom_components")
        parent.__path__ = [str(root)]
        sys.modules["custom_components"] = parent
    if "custom_components.einkaufsliste" not in sys.modules:
        package = types.ModuleType("custom_components.einkaufsliste")
        package.__path__ = [str(root / "einkaufsliste")]
        sys.modules["custom_components.einkaufsliste"] = package
    return importlib.import_module("custom_components.einkaufsliste.price_feed")


class PriceFeedTests(unittest.TestCase):
    def test_https_only(self):
        feed = import_pure_module()
        self.assertEqual(feed.validate_feed_url("https://example.org/prices.json"),
                         "https://example.org/prices.json")
        for url in ("http://example.org", "file:///etc/passwd", "https://user:pass@example.org"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                feed.validate_feed_url(url)

    def test_only_verified_and_selected_market(self):
        feed = import_pure_module()
        now = datetime.now(timezone.utc).isoformat()
        base = dict(market="dm", variant_id="chicken.raw.fillet", article_name="Filet",
                    price_eur="4.99", quantity="500", unit="g",
                    observed_at=now, source="https://example.org/offer", verified=True)
        result = feed.parse_offers({"offers": [
            base, {**base, "market": "aldi"}, {**base, "verified": False},
            {**base, "price_eur": "invalid"}, {**base, "unit": "unbekannt"},
        ]}, ("dm",))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].price_eur, Decimal("4.99"))

    def test_invalid_payload(self):
        feed = import_pure_module()
        with self.assertRaises(ValueError):
            feed.parse_offers({"products": []}, ("dm",))

    def test_unverified_source_cannot_be_used(self):
        feed = import_pure_module()
        now = datetime.now(timezone.utc).isoformat()
        offer = dict(market="dm", variant_id="chicken.raw.fillet", article_name="Filet",
                     price_eur="4.99", quantity="500", unit="g",
                     observed_at=now, source="http://unsafe.invalid/", verified=True)
        self.assertEqual(feed.parse_offers({"offers": [offer]}, ("dm",)), [])


if __name__ == "__main__":
    unittest.main()
