"""Offline tests for the explicit, atomic price-data reset."""
import asyncio
import copy
import importlib
import unittest
from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk

EAN = "4066447319637"


class Prefs:
    def __init__(self, data):
        self.lock = asyncio.Lock()
        self.store = MemoryDisk()
        self.data = copy.deepcopy(data)


FULL = {
    "receipt_prices": [{"id": "x", "product_code": EAN}],
    "kaufland_receipt_hashes": ["a" * 64],
    "kaufland_import_keys": ["k"],
    "kaufland_receipt_text_ean": {"wasser": EAN},
    "kaufland_receipt_text_item": {"wasser": "Wasser"},
    "item_receipt_prices": {"wasser": [{"price_eur": "0.59"}]},
    "item_selections": {"wasser": {"market": "kaufland", "product_code": EAN}},
    "choices": {"kaffee": "coffee.ground"},
    "barcode_links": {"coffee.ground": EAN},
    "kaufland_offer_links": {"coffee.ground": "123456"},
    "kaufland_verified_products": {EAN: {"variant_id": "coffee.ground"}},
    "kaufland_import_hmac_secret": "keep-me",
    "unrelated_future_key": {"x": 1},
}


class PriceResetTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.unit = importlib.import_module("custom_components.einkaufsliste.price_reset")

    def test_reset_removes_all_price_keys_and_keeps_the_rest(self):
        prefs = Prefs(FULL)
        removed = asyncio.run(self.unit.async_reset_price_data(prefs, confirm=True))
        self.assertEqual(removed["receipt_prices"], 1)
        self.assertEqual(removed["item_selections"], 1)
        self.assertEqual(set(removed), set(self.unit.RESET_KEYS))
        self.assertEqual(prefs.store.disk, {
            "choices": {},
            "kaufland_import_hmac_secret": "keep-me",
            "unrelated_future_key": {"x": 1},
        })
        self.assertEqual(prefs.data, prefs.store.disk)

    def test_requires_explicit_confirm(self):
        for value in (False, None, "true", 1):
            with self.subTest(value=value):
                prefs = Prefs(FULL)
                with self.assertRaises(ValueError):
                    asyncio.run(self.unit.async_reset_price_data(prefs, confirm=value))
                self.assertIsNone(prefs.store.disk)
                self.assertEqual(prefs.data, FULL)

    def test_failed_save_keeps_in_memory_state(self):
        prefs = Prefs(FULL)
        prefs.store.fail_next = True
        with self.assertRaises(OSError):
            asyncio.run(self.unit.async_reset_price_data(prefs, confirm=True))
        self.assertEqual(prefs.data, FULL)

    def test_empty_store_and_idempotent(self):
        prefs = Prefs({"choices": {}})
        self.assertEqual(asyncio.run(self.unit.async_reset_price_data(prefs, confirm=True)),
                         {"choices": 0})
        self.assertEqual(asyncio.run(self.unit.async_reset_price_data(prefs, confirm=True)),
                         {"choices": 0})
        self.assertEqual(prefs.data, {"choices": {}})

    def test_invalid_store_rejected(self):
        with self.assertRaises(ValueError):
            self.unit.reset_candidate(["bad"])


if __name__ == "__main__":
    unittest.main()
