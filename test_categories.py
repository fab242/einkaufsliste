"""Offline tests for the editable favourite categories (no Home Assistant needed)."""
import asyncio
import copy
import importlib
import unittest
from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk


class Prefs:
    def __init__(self, data=None):
        self.lock = asyncio.Lock()
        self.store = MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {"choices": {}})


def mod():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.categories")


class NormalizeTests(unittest.TestCase):
    def setUp(self):
        self.c = mod()

    def test_defaults_without_stored_data(self):
        rows = self.c.get_categories({"choices": {}})
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0]["name"], "Obst & Gemüse")
        self.assertEqual(rows[-1]["name"], "Sonstiges")
        rows[0]["name"] = "geändert"   # callers get copies, never the module constant
        self.assertEqual(self.c.get_categories({})[0]["name"], "Obst & Gemüse")

    def test_invalid_stored_data_falls_back_to_defaults(self):
        for bad in ("x", [], [{"name": ""}], [{"name": "A"}, {"name": "a"}], 5):
            with self.subTest(bad=bad):
                self.assertEqual(len(self.c.get_categories({"categories": bad})), 8)

    def test_fallback_is_added_and_kept_last(self):
        rows = self.c.normalize_categories([{"name": "Tiefkühl", "icon": "mdi:snowflake"}])
        self.assertEqual([r["name"] for r in rows], ["Tiefkühl", "Sonstiges"])
        rows = self.c.normalize_categories([
            {"name": "sonstiges", "icon": "mdi:star"}, {"name": "Tiefkühl"}])
        self.assertEqual([r["name"] for r in rows], ["Tiefkühl", "Sonstiges"])
        self.assertEqual(rows[-1]["icon"], "mdi:star")

    def test_name_rules(self):
        ok = self.c.normalize_categories([{"name": "  Tiefe   Kühlung "}])
        self.assertEqual(ok[0]["name"], "Tiefe Kühlung")
        for bad in ("", "   ", "x" * 41, "A\x00B", 5, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.c.normalize_categories([{"name": bad}])
        with self.assertRaises(ValueError):
            self.c.normalize_categories([{"name": "Brot"}, {"name": " brot "}])

    def test_icon_rules(self):
        rows = self.c.normalize_categories([{"name": "A"}, {"name": "B", "icon": " MDI:Cheese "}])
        self.assertEqual(rows[0]["icon"], "mdi:tag-outline")
        self.assertEqual(rows[1]["icon"], "mdi:cheese")
        for bad in ("🧀", "cheese", "mdi:", "mdi:a b", "<b>", "mdi:" + "a" * 70, 5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.c.normalize_categories([{"name": "A", "icon": bad}])

    def test_structure_limits(self):
        for bad in (None, "x", [], {}, ["A"], [{"name": "A", "color": "red"}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.c.normalize_categories(bad)
        many = [{"name": f"K{i}"} for i in range(30)]
        self.assertEqual(len(self.c.normalize_categories(many)), 31)  # 30 + Sonstiges
        with self.assertRaises(ValueError):
            self.c.normalize_categories(many + [{"name": "K30"}])

    def test_aliases(self):
        rows = self.c.normalize_categories([
            {"name": "Milchprodukte", "aliases": ["Milch, Käse & Eier", "Milch, Käse & Eier", "Vorrat"]},
            {"name": "Vorrat", "aliases": ["Milch, Käse & Eier", "Alt"]},
            {"name": "Brot", "aliases": ["milchprodukte", "Alt"]},
        ])
        by = {r["name"]: r.get("aliases", []) for r in rows}
        self.assertEqual(by["Milchprodukte"], ["Milch, Käse & Eier"])   # "Vorrat" is a real name
        self.assertEqual(by["Vorrat"], ["Alt"])                         # owned once only
        self.assertEqual(by["Brot"], [])                                # equals a real name
        many = [f"Alt{i}" for i in range(9)]
        rows = self.c.normalize_categories([{"name": "A", "aliases": many}])
        self.assertEqual(len(rows[0]["aliases"]), 5)

    def test_input_is_not_mutated(self):
        raw = [{"name": " A ", "icon": "MDI:x", "aliases": ["B"]}]
        before = copy.deepcopy(raw)
        self.c.normalize_categories(raw)
        self.assertEqual(raw, before)

    def test_save_roundtrip_is_stable(self):
        rows = self.c.normalize_categories([{"name": "A", "aliases": ["B"]}])
        self.assertEqual(self.c.normalize_categories(rows), rows)


class SaveTests(unittest.IsolatedAsyncioTestCase):
    async def test_saves_atomically_and_keeps_other_state(self):
        c = mod()
        prefs = Prefs({"choices": {"x": "y"}, "item_receipt_prices": {"milch": [1]}})
        out = await c.async_save_categories(prefs, [{"name": "Tiefkühl", "icon": "mdi:snowflake"}])
        self.assertEqual(out["count"], 2)
        self.assertEqual(prefs.data["choices"], {"x": "y"})
        self.assertEqual(prefs.data["item_receipt_prices"], {"milch": [1]})
        self.assertEqual(prefs.store.disk["categories"][0]["name"], "Tiefkühl")
        self.assertEqual(c.get_categories(prefs.data)[0]["name"], "Tiefkühl")

    async def test_disk_fault_leaves_memory_unchanged(self):
        c = mod()
        prefs = Prefs({"choices": {}})
        await c.async_save_categories(prefs, [{"name": "A"}])
        prefs.store.fail_next = True
        with self.assertRaises(OSError):
            await c.async_save_categories(prefs, [{"name": "B"}])
        self.assertEqual(c.get_categories(prefs.data)[0]["name"], "A")

    async def test_invalid_input_saves_nothing(self):
        c = mod()
        prefs = Prefs()
        with self.assertRaises(ValueError):
            await c.async_save_categories(prefs, [{"name": "A"}, {"name": "a"}])
        self.assertIsNone(prefs.store.disk)
        self.assertNotIn("categories", prefs.data)

    async def test_parallel_saves_do_not_interleave(self):
        c = mod()
        prefs = Prefs()
        await asyncio.gather(*(c.async_save_categories(prefs, [{"name": f"K{i}"}]) for i in range(5)))
        self.assertEqual(prefs.store.started, 5)
        self.assertEqual(c.get_categories(prefs.data), c.normalize_categories(prefs.store.disk["categories"]))


class ResetKeepsCategoriesTests(unittest.TestCase):
    def test_price_reset_does_not_touch_categories(self):
        import_pure_module()
        reset = importlib.import_module("custom_components.einkaufsliste.price_reset")
        state = {"choices": {"a": "b"}, "categories": [{"name": "A", "icon": "mdi:x"}]}
        new, removed = reset.reset_candidate(state)
        self.assertEqual(new["categories"], state["categories"])
        self.assertNotIn("categories", removed)


if __name__ == "__main__":
    unittest.main()
