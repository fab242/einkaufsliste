"""Offline tests for the HA Store import bridge. No HA, HTTP or account used."""
import asyncio
import copy
import importlib
import json
import unittest

from test_ha_price_feed import import_pure_module

SECRET_TEST_EAN = "4066447319637"
PRODUCTS = {
    SECRET_TEST_EAN: {
        "variant_id": "test_500g", "pack_quantity": 500, "pack_unit": "g",
    }
}


def make_receipt(ident="synthetic_test_001", **overrides):
    receipt = {
        "id": ident, "country": "DE", "currency": "EUR", "date": "2026-10-26",
        "positions": [{
            "name": "Synthetic item", "quantity": 2, "quantityUnit": "ST",
            "unitPrice": 125, "total": 250, "gtin": SECRET_TEST_EAN,
            "package": {"quantity": 500, "unit": "g"},
        }],
        "refundPositions": [], "sum": 250,
    }
    receipt.update(overrides)
    return receipt


class MemoryDisk:
    """Emulates an all-or-nothing file save, including a failed save."""
    def __init__(self):
        self.disk = None
        self.fail_next = False
        self.started = 0

    async def async_save(self, snapshot):
        self.started += 1
        await asyncio.sleep(0)
        if self.fail_next:
            self.fail_next = False
            raise OSError("Synthetic disk fault")
        self.disk = json.loads(json.dumps(snapshot))


class PreferenceFixture:
    def __init__(self, disk=None, data=None):
        self.lock = asyncio.Lock()
        self.store = disk or MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {
            "choices": {"milk": "test"},
            "item_selections": {"water": {"market": "kaufland"}},
            "barcode_links": {"test_500g": SECRET_TEST_EAN},
            "receipt_prices": [{
                "product_code": SECRET_TEST_EAN, "market": "kaufland",
                "price_eur": "0.89", "purchased_on": "2026-10-25",
                "discounted": False, "store_label": "", "id": "legacy_existing",
            }],
            "kaufland_verified_products": copy.deepcopy(PRODUCTS),
        })


class KauflandHaBridgeTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.bridge = importlib.import_module("custom_components.einkaufsliste.kaufland_ha_import")

    def do(self, coro):
        return asyncio.run(coro)

    def test_atomic_import_and_restart_idempotency(self):
        fixture = PreferenceFixture()
        before = copy.deepcopy(fixture.data)
        self.assertEqual(self.do(self.bridge.async_import_verified_receipt(
            fixture, make_receipt())), 1)
        saved = fixture.store.disk
        self.assertEqual(saved["choices"], before["choices"])
        self.assertEqual(saved["item_selections"], before["item_selections"])
        self.assertEqual(saved["barcode_links"], before["barcode_links"])
        self.assertEqual(saved["receipt_prices"][0], before["receipt_prices"][0])
        self.assertEqual(len(saved["receipt_prices"]), 2)
        self.assertEqual(saved["receipt_prices"][1]["price_eur"], "1.25")
        self.assertEqual(saved["receipt_prices"][1]["market"], "kaufland")
        self.assertEqual(len(saved["kaufland_import_keys"]), 1)
        self.assertEqual(len(saved["kaufland_import_hmac_secret"]), 64)
        self.assertNotIn("synthetic_test_001", json.dumps(saved))
        restarted = PreferenceFixture(fixture.store, saved)
        self.assertEqual(self.do(self.bridge.async_import_verified_receipt(
            restarted, make_receipt())), 0)
        self.assertEqual(restarted.store.disk, saved)

    def test_unconfirmed_identity_discount_and_refunds_rejected(self):
        for overrides in (
            {"sum": 249},
            {"saving": 10},
            {"refundPositions": [{"name": "refund"}]},
            {"positions": [{**make_receipt()["positions"][0],
                             "package": {"quantity": 750, "unit": "g"}}]},
        ):
            with self.subTest(overrides=overrides):
                fixture = PreferenceFixture()
                before = copy.deepcopy(fixture.data)
                with self.assertRaises(ValueError):
                    self.do(self.bridge.async_import_verified_receipt(
                        fixture, make_receipt(**overrides)))
                self.assertEqual(fixture.data, before)
                self.assertIsNone(fixture.store.disk)

    def test_unknown_product_cannot_authorize_its_own_mapping(self):
        fixture = PreferenceFixture()
        fixture.data["kaufland_verified_products"] = {}
        with self.assertRaises(ValueError):
            self.do(self.bridge.async_import_verified_receipt(
                fixture, make_receipt()))
        self.assertIsNone(fixture.store.disk)

    def test_failed_save_leaves_original_memory_and_disk_intact(self):
        fixture = PreferenceFixture()
        original = copy.deepcopy(fixture.data)
        fixture.store.fail_next = True
        with self.assertRaises(OSError):
            self.do(self.bridge.async_import_verified_receipt(fixture, make_receipt()))
        self.assertEqual(fixture.data, original)
        self.assertIsNone(fixture.store.disk)
        self.assertEqual(self.do(self.bridge.async_import_verified_receipt(
            fixture, make_receipt())), 1)
        self.assertEqual(len(fixture.store.disk["receipt_prices"]), 2)

    def test_corrupt_secret_and_index_fail_closed(self):
        for field, value in (
            ("kaufland_import_hmac_secret", "invalid"),
            ("kaufland_import_keys", ["invalid"]),
            ("kaufland_import_keys", ["a" * 64]),
        ):
            with self.subTest(field=field, value=value):
                fixture = PreferenceFixture()
                fixture.data[field] = value
                with self.assertRaises(ValueError):
                    self.do(self.bridge.async_import_verified_receipt(fixture, make_receipt()))

    def test_concurrent_duplicate_import_writes_only_once(self):
        async def exercise():
            fixture = PreferenceFixture()
            one = make_receipt()
            counts = await asyncio.gather(*(
                self.bridge.async_import_verified_receipt(fixture, one)
                for _ in range(12)
            ))
            return counts, fixture
        counts, fixture = self.do(exercise())
        self.assertEqual(counts.count(1), 1)
        self.assertEqual(counts.count(0), 11)
        self.assertEqual(len(fixture.store.disk["receipt_prices"]), 2)
        self.assertEqual(len(fixture.store.disk["kaufland_import_keys"]), 1)

    def test_two_parallel_different_receipts_preserve_legacy_data(self):
        async def exercise():
            fixture = PreferenceFixture()
            results = await asyncio.gather(
                self.bridge.async_import_verified_receipt(fixture, make_receipt("receipt_A")),
                self.bridge.async_import_verified_receipt(fixture, make_receipt("receipt_B")),
            )
            return results, fixture
        results, fixture = self.do(exercise())
        self.assertEqual(results, [1, 1])
        self.assertEqual(len(fixture.store.disk["receipt_prices"]), 3)
        self.assertEqual(len(fixture.store.disk["kaufland_import_keys"]), 2)
        self.assertEqual(fixture.store.disk["choices"]["milk"], "test")

    def test_full_archive_no_write(self):
        fixture = PreferenceFixture()
        fixture.data["receipt_prices"] = [fixture.data["receipt_prices"][0]] * 3000
        with self.assertRaises(ValueError):
            self.do(self.bridge.async_import_verified_receipt(fixture, make_receipt()))
        self.assertIsNone(fixture.store.disk)

    def test_no_network_or_ha_services_exposed(self):
        self.assertFalse(hasattr(self.bridge, "login"))
        self.assertFalse(hasattr(self.bridge, "fetch"))
        self.assertFalse(hasattr(self.bridge, "sync"))


if __name__ == "__main__":
    unittest.main()
