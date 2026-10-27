"""Offline regression for one pending iOS bon to atomic historical price import."""
import asyncio
import copy
import importlib
import json
import unittest
from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk

FINGERPRINT = "a" * 64
EAN = "4066447319637"


class Fixture:
    def __init__(self, disk=None, data=None):
        self.lock = asyncio.Lock()
        self.store = disk or MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {
            "choices": {"test": "coffee.ground"},
            "barcode_links": {"coffee.ground": EAN},
            "item_selections": {"test": {"market": "kaufland"}},
            "receipt_prices": [{"id": "old_price", "product_code": EAN,
                "market": "kaufland", "price_eur": "0.99", "purchased_on": "2026-10-25"}],
        })


def pending(discount=False):
    return {"bon_date": "2026-10-26", "manual_price_required": discount,
        "items": [{"name": "Synthetischer Artikel", "quantity": "2",
                   "unit_eur": "1.25", "total_eur": "2.50", "product_code": None,
                   "eligible": True, "reason": None}]}


def selections(ean=EAN, price="1.25"):
    return json.dumps([{"index": 0, "product_code": ean, "price_eur": price}])


class PendingImportTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.unit = importlib.import_module("custom_components.einkaufsliste.kaufland_pending_confirm")

    def do(self, coro):
        return asyncio.run(coro)

    def test_import_preserves_user_data_and_is_idempotent_on_restart(self):
        prefs = Fixture()
        original = copy.deepcopy(prefs.data)
        self.assertEqual(self.do(self.unit.async_commit_pending(
            prefs, pending(), FINGERPRINT, selections())), 1)
        disk = prefs.store.disk
        for key in ("choices", "barcode_links", "item_selections"):
            self.assertEqual(disk[key], original[key])
        self.assertEqual(disk["receipt_prices"][0], original["receipt_prices"][0])
        self.assertEqual(disk["receipt_prices"][1]["price_eur"], "1.25")
        self.assertEqual(disk["kaufland_receipt_hashes"], [FINGERPRINT])
        restarted = Fixture(prefs.store, disk)
        with self.assertRaises(ValueError):
            self.do(self.unit.async_commit_pending(
                restarted, pending(), FINGERPRINT, selections()))
        self.assertEqual(restarted.store.disk, disk)

    def test_malformed_invalid_and_ineligible_never_write(self):
        cases = [
            (pending(), selections("4066447319638")),
            (pending(), selections(price="1.24")),
            (pending(), selections(price="1.26")),
            (pending(), "[]"),
            (pending(), "not_json"),
            ({"bon_date": "2026-10-26", "items": []}, selections()),
            ({**pending(), "items": [{**pending()["items"][0], "eligible": False}]}, selections()),
        ]
        for bon, choice in cases:
            with self.subTest(choice=choice):
                f = Fixture()
                with self.assertRaises((ValueError, KeyError)):
                    self.do(self.unit.async_commit_pending(f, bon, FINGERPRINT, choice))
                self.assertIsNone(f.store.disk)
                self.assertNotIn("kaufland_receipt_hashes", f.data)

    def test_discount_requires_manually_confirmed_price(self):
        f = Fixture()
        self.assertEqual(self.do(self.unit.async_commit_pending(
            f, pending(True), FINGERPRINT, selections(price="1.10"))), 1)
        self.assertTrue(f.data["receipt_prices"][1]["discounted"])
        other = Fixture()
        with self.assertRaises(ValueError):
            self.do(self.unit.async_commit_pending(
                other, pending(True), FINGERPRINT, selections(price="1.50")))

    def test_atomic_failure_does_not_poison_in_memory_index(self):
        f = Fixture()
        initial = copy.deepcopy(f.data)
        f.store.fail_next = True
        with self.assertRaises(OSError):
            self.do(self.unit.async_commit_pending(
                f, pending(), FINGERPRINT, selections()))
        self.assertEqual(f.data, initial)
        self.assertIsNone(f.store.disk)
        self.assertEqual(self.do(self.unit.async_commit_pending(
            f, pending(), FINGERPRINT, selections())), 1)

    def test_parallel_duplicate_one_commit_only(self):
        async def run():
            f = Fixture()
            results = await asyncio.gather(*(
                self.unit.async_commit_pending(f, pending(), FINGERPRINT, selections())
                for _ in range(8)), return_exceptions=True)
            return f, results
        f, results = self.do(run())
        self.assertEqual(sum(x == 1 for x in results), 1)
        self.assertEqual(sum(isinstance(x, ValueError) for x in results), 7)
        self.assertEqual(len(f.store.disk["receipt_prices"]), 2)
        self.assertEqual(len(f.store.disk["kaufland_receipt_hashes"]), 1)

    def test_no_network_entrypoints(self):
        self.assertFalse(hasattr(self.unit, "login"))
        self.assertFalse(hasattr(self.unit, "fetch"))


if __name__ == "__main__":
    unittest.main()
