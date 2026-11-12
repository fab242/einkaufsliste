"""Offline tests for the archive of printed shopping lists (no Home Assistant needed)."""
import asyncio
import copy
import importlib
import unittest
from datetime import datetime, timedelta, timezone

from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk

TZ = timezone(timedelta(hours=1))


class Prefs:
    def __init__(self, data=None):
        self.lock = asyncio.Lock()
        self.store = MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {"choices": {}})


class FailingDisk:
    async def async_save(self, data):
        raise OSError("disk full")


def mod():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.archive")


def at(day, hour=8):
    return datetime(2026, 11, day, hour, 30, tzinfo=TZ)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.a = mod()

    def run_async(self, coro):
        return asyncio.run(coro)

    def test_empty_archive(self):
        self.assertEqual(self.a.get_archive({"choices": {}}), [])
        self.assertEqual(self.a.get_archive("x"), [])
        self.assertEqual(self.a.get_archive({"archive": "kaputt"}), [])

    def test_archive_keeps_items_and_other_data(self):
        p = Prefs({"choices": {"milch": "v1"}, "categories": [{"name": "X"}]})
        out = self.run_async(self.a.async_archive_list(p, [
            {"summary": "  Milch ", "description": "2"}, {"summary": "Brot"}], at(12)))
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["dropped"], 0)
        row = out["lists"][0]
        self.assertEqual(row["created"], "2026-11-12T08:30:00+01:00")
        self.assertEqual(row["items"], [{"summary": "Milch", "description": "2"},
                                        {"summary": "Brot", "description": ""}])
        self.assertEqual(p.data["choices"], {"milch": "v1"})
        self.assertEqual(p.data["categories"], [{"name": "X"}])
        self.assertEqual(p.store.disk["archive"], p.data["archive"], "saved to disk")

    def test_max_ten_drops_oldest(self):
        p = Prefs()
        ids = []
        for day in range(1, 12):
            out = self.run_async(self.a.async_archive_list(p, [{"summary": f"Artikel {day}"}], at(day)))
            ids.append(out["id"])
        self.assertEqual(out["count"], 10)
        self.assertEqual(out["dropped"], 1)
        lists = self.a.get_archive(p.data)
        self.assertEqual(len(lists), 10)
        self.assertEqual(lists[0]["items"][0]["summary"], "Artikel 11", "newest first")
        self.assertEqual(lists[-1]["items"][0]["summary"], "Artikel 2", "oldest (day 1) removed")
        self.assertNotIn(ids[0], [r["id"] for r in lists])

    def test_same_day_lists_stay_separate(self):
        p = Prefs()
        self.run_async(self.a.async_archive_list(p, [{"summary": "A"}], at(12, 8)))
        self.run_async(self.a.async_archive_list(p, [{"summary": "B"}], at(12, 18)))
        lists = self.a.get_archive(p.data)
        self.assertEqual([r["items"][0]["summary"] for r in lists], ["B", "A"])

    def test_rejects_bad_input_without_change(self):
        p = Prefs()
        self.run_async(self.a.async_archive_list(p, [{"summary": "A"}], at(12)))
        before = copy.deepcopy(p.data)
        for bad in ([], "x", [{"summary": ""}], [{"summary": "A", "uid": "1"}],
                    [{"summary": "A" * 161}], [{"summary": 5}], [{"summary": "A\u0000"}],
                    [{"summary": "A"}] * 301):
            with self.assertRaises(ValueError):
                self.run_async(self.a.async_archive_list(p, bad, at(13)))
        with self.assertRaises(ValueError):
            self.run_async(self.a.async_archive_list(p, [{"summary": "A"}], datetime(2026, 11, 13)))
        self.assertEqual(p.data, before)

    def test_failed_save_keeps_memory(self):
        p = Prefs()
        p.store = FailingDisk()
        with self.assertRaises(OSError):
            self.run_async(self.a.async_archive_list(p, [{"summary": "A"}], at(12)))
        self.assertNotIn("archive", p.data)

    def test_invalid_stored_lists_are_skipped(self):
        good = {"id": "a" * 16, "created": "2026-11-10T08:00:00+01:00",
                "items": [{"summary": "Milch", "description": ""}]}
        state = {"archive": [good, {"id": "x"}, {"id": "b" * 16, "created": "kein Datum", "items": []},
                             "Müll", dict(good, id="c" * 16, items=[])]}
        self.assertEqual(self.a.get_archive(state), [good])


if __name__ == "__main__":
    unittest.main()
