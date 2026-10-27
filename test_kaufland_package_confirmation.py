"""Offline tests for exact Kaufland EAN/pack confirmations and revocation."""
import asyncio
import copy
import importlib
import unittest

from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk, make_receipt

CODE = "4066447319637"
VARIANT = "coffee.ground"
PACK = {"pack_quantity": 500, "pack_unit": "g"}


class FakePreference:
    def __init__(self, data=None, store=None):
        self.data = copy.deepcopy(data if data is not None else {
            "choices": {"water": "water"},
            "item_selections": {"water": {"market": "kaufland"}},
            "barcode_links": {VARIANT: CODE},
            "receipt_prices": [{"id": "existing", "market": "kaufland",
                                "product_code": CODE, "price_eur": "0.99",
                                "purchased_on": "2026-10-25"}],
        })
        self.store = store or MemoryDisk()
        self.lock = asyncio.Lock()


class PackageConfirmationTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.module = importlib.import_module(
            "custom_components.einkaufsliste.kaufland_package_confirmation")
        self.bridge = importlib.import_module(
            "custom_components.einkaufsliste.kaufland_ha_import")
        self.parser = importlib.import_module(
            "custom_components.einkaufsliste.kaufland_de_offline")

    def go(self, operation):
        return asyncio.run(operation)

    def confirm(self, fixture, *, product_code=CODE, variant_id=VARIANT,
                pack_quantity=500, pack_unit="g", confirmed=True):
        return self.module.async_confirm_package(
            fixture, product_code, variant_id, pack_quantity, pack_unit,
            confirmed=confirmed)

    def test_save_restart_revoke_preserve_unrelated_data(self):
        pref = FakePreference()
        original = copy.deepcopy(pref.data)
        listing = self.module.list_confirmations(pref.data)
        self.assertIn({"variant_id": VARIANT, "name": "Gemahlener Kaffee"},
                      listing["variants"])
        self.assertEqual(listing["confirmed"], [])
        self.assertTrue(self.go(self.confirm(pref)))
        saved = pref.store.disk
        self.assertEqual(saved["choices"], original["choices"])
        self.assertEqual(saved["receipt_prices"], original["receipt_prices"])
        self.assertEqual(saved["barcode_links"], original["barcode_links"])
        self.assertEqual(saved["kaufland_verified_products"][CODE],
                         {"variant_id": VARIANT, **PACK})
        self.assertEqual(self.go(self.confirm(pref)), False)
        restarted = FakePreference(data=saved, store=pref.store)
        self.assertEqual(len(self.module.list_confirmations(restarted.data)["confirmed"]), 1)
        self.assertTrue(self.go(self.module.async_revoke_package(restarted, CODE)))
        self.assertNotIn(CODE, restarted.store.disk["kaufland_verified_products"])
        self.assertEqual(restarted.store.disk["receipt_prices"], original["receipt_prices"])
        self.assertEqual(restarted.store.disk["choices"], original["choices"])
        self.assertFalse(self.go(self.module.async_revoke_package(restarted, CODE)))

    def test_missing_express_consent_and_bad_fields_never_write(self):
        invalid = (
            {"confirmed": False}, {"confirmed": 1}, {"variant_id": "made.up"},
            {"pack_quantity": True}, {"pack_quantity": 1.25},
            {"pack_quantity": 0}, {"pack_quantity": 1000001},
            {"pack_unit": "kg"}, {"product_code": "12345678"},
            {"product_code": "4066447319638"},
        )
        for override in invalid:
            with self.subTest(override=override):
                pref = FakePreference()
                with self.assertRaises(ValueError):
                    self.go(self.confirm(pref, **override))
                self.assertIsNone(pref.store.disk)
                self.assertNotIn("kaufland_verified_products", pref.data)

    def test_conflicting_confirmation_requires_revoke(self):
        pref = FakePreference()
        self.go(self.confirm(pref))
        before = copy.deepcopy(pref.data)
        with self.assertRaises(ValueError):
            self.go(self.confirm(pref, pack_quantity=750))
        self.assertEqual(pref.data, before)
        self.assertTrue(self.go(self.module.async_revoke_package(pref, CODE)))
        self.assertTrue(self.go(self.confirm(pref, pack_quantity=750)))
        self.assertEqual(pref.data["kaufland_verified_products"][CODE]["pack_quantity"], 750)

    def test_simulated_disk_error_preserves_active_state(self):
        pref = FakePreference()
        original = copy.deepcopy(pref.data)
        pref.store.fail_next = True
        with self.assertRaises(OSError):
            self.go(self.confirm(pref))
        self.assertEqual(pref.data, original)
        self.assertIsNone(pref.store.disk)
        self.assertTrue(self.go(self.confirm(pref)))
        original = copy.deepcopy(pref.data)
        pref.store.fail_next = True
        with self.assertRaises(OSError):
            self.go(self.module.async_revoke_package(pref, CODE))
        self.assertEqual(pref.data, original)
        self.assertEqual(pref.store.disk, original)

    def test_concurrent_confirmation_and_repeated_clicks(self):
        async def exercise():
            pref = FakePreference()
            outcomes = await asyncio.gather(*(self.confirm(pref) for _ in range(9)))
            return outcomes, pref
        results, pref = self.go(exercise())
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 8)
        self.assertEqual(pref.store.started, 1)

    def test_confirmation_enables_existing_offline_contract_only(self):
        pref = FakePreference()
        self.go(self.confirm(pref))
        valid_receipt = make_receipt()
        preview, _ = self.parser.parse_synthetic(
            {"transactions": [valid_receipt]}, secret=b"only-test-key" * 4,
            verified_products=pref.data["kaufland_verified_products"])
        self.assertTrue(preview[0]["items"][0]["eligible_for_automatic_price"])
        self.assertEqual(self.go(self.bridge.async_import_verified_receipt(
            pref, valid_receipt)), 1)
        self.assertEqual(len(pref.data["receipt_prices"]), 2)
        self.assertEqual(len(pref.data["kaufland_import_keys"]), 1)
        self.go(self.module.async_revoke_package(pref, CODE))
        with self.assertRaises(ValueError):
            self.go(self.bridge.async_import_verified_receipt(
                pref, make_receipt("later_receipt")))
        self.assertEqual(len(pref.data["receipt_prices"]), 2)

    def test_invalid_existing_mapping_fail_closed(self):
        pref = FakePreference({"kaufland_verified_products": {
            CODE: {"variant_id": "not-registered", **PACK},
        }})
        original = copy.deepcopy(pref.data)
        with self.assertRaises(ValueError):
            self.go(self.confirm(pref))
        self.assertEqual(pref.data, original)
        self.assertIsNone(pref.store.disk)


if __name__ == "__main__":
    unittest.main()
