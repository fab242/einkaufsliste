"""Offline tests for the archive of printed shopping lists (no Home Assistant needed)."""
import asyncio
import copy
import importlib
import unittest
from datetime import datetime, timedelta, timezone
from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk


class Prefs:
    def __init__(self, data=None):
        self.lock = asyncio.Lock()
        self.store = MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {"choices": {"x": "y"}})


def mod():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.archive")


T0 = datetime(2026, 11, 12, 8, 0, tzinfo=timezone.utc)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.a = mod()

    def run_async(self, coro):
        return asyncio.run(coro)

    def test_empty_without_stored_data(self):
        self.assertEqual(self.a.get_archive({"choices": {}}), [])
        self.assertEqual(self.a.get_archive(None), [])

    def test_add_keeps_other_data_and_orders_newest_first(self):
        p = Prefs()
        self.run_async(self.a.async_add_list(p, [{"name": "Milch", "qty": "2"}], T0))
        out = self.run_async(self.a.async_add_list(p, [{"name": " Brot ", "qty": ""}],
                                                    T0 + timedelta(hours=1)))
        self.assertEqual(out["count"], 2)
        self.assertEqual([l["items"][0]["name"] for l in out["lists"]], ["Brot", "Milch"])
        self.assertNotIn("qty", out["lists"][0]["items"][0], "empty quantity is omitted")
        self.assertEqual(out["lists"][1]["items"][0]["qty"], "2")
        self.assertEqual(p.data["choices"], {"x": "y"}, "other store data untouched")
        self.assertEqual(p.store.disk["archive"], p.data["archive"])

    def test_max_ten_drops_oldest(self):
        p = Prefs()
        for i in range(12):
            out = self.run_async(self.a.async_add_list(p, [{"name": f"Artikel {i}"}],
                                                        T0 + timedelta(days=i)))
        self.assertEqual(out["count"], 10)
        self.assertEqual(out["dropped"], 1)
        names = [l["items"][0]["name"] for l in self.a.get_archive(p.data)]
        self.assertEqual(names, [f"Artikel {i}" for i in range(11, 1, -1)])

    def test_rejections_change_nothing(self):
        p = Prefs()
        self.run_async(self.a.async_add_list(p, [{"name": "Milch"}], T0))
        before = copy.deepcopy(p.data)
        for bad in ([], "x", [{"name": ""}], [{"name": "A", "price": 1}], [{"name": 5}],
                    [{"name": "x" * 161}], [{"name": "A", "qty": "y" * 41}], [{"name": "A\u0007"}],
                    [{"name": f"n{i}"} for i in range(301)]):
            with self.assertRaises(ValueError):
                self.run_async(self.a.async_add_list(p, bad, T0))
        self.assertEqual(p.data, before)

    def test_failed_save_keeps_memory(self):
        p = Prefs()
        self.run_async(self.a.async_add_list(p, [{"name": "Milch"}], T0))
        before = copy.deepcopy(p.data)
        p.store.fail_next = True
        with self.assertRaises(OSError):
            self.run_async(self.a.async_add_list(p, [{"name": "Brot"}], T0 + timedelta(hours=1)))
        self.assertEqual(p.data, before)

    def test_invalid_stored_entries_are_skipped(self):
        good = {"id": "abc123", "created": T0.isoformat(), "items": [{"name": "Milch"}]}
        state = {"archive": [good, {"id": "x"}, "junk",
                             {"id": "bad id", "created": T0.isoformat(), "items": [{"name": "A"}]},
                             {"id": "def456", "created": "2026-11-11T08:00:00", "items": [{"name": "Brot"}]}]}
        rows = self.a.get_archive(state)
        self.assertEqual([r["id"] for r in rows], ["abc123", "def456"])
        self.assertTrue(rows[1]["created"].endswith("+00:00"))


if __name__ == "__main__":
    unittest.main()
