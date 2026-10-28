"""Offline tests for the simple bon flow (suggestions, scan match, save)."""
import asyncio
import copy
import importlib
import json
import unittest
from test_ha_price_feed import import_pure_module
from test_kaufland_ha_import import MemoryDisk

FP = "c" * 64
EAN = "4066447319637"
EAN2 = "4006381333931"


class Prefs:
    def __init__(self, data=None):
        self.lock = asyncio.Lock()
        self.store = MemoryDisk()
        self.data = copy.deepcopy(data if data is not None else {"choices": {}})


def bon(manual=False):
    return {"bon_date": "2026-10-26", "manual_price_required": manual, "items": [
        {"name": "MINERALW. STILL 1,5L", "quantity": "1", "unit_eur": "0.59",
         "total_eur": "0.59", "product_code": None, "eligible": True},
        {"name": "K-CLASSIC H-MILCH 3,5%", "quantity": "2", "unit_eur": "1.09",
         "total_eur": "2.18", "product_code": None, "eligible": True},
        {"name": "PFAND 0,25", "quantity": "1", "unit_eur": "0.25",
         "total_eur": "0.25", "product_code": None, "eligible": False},
        {"name": "MILCHREIS VANILLE", "quantity": "1", "unit_eur": "0.79",
         "total_eur": "0.79", "product_code": None, "eligible": True},
        {"name": "BANANEN", "quantity": "1,234", "unit_eur": None,
         "total_eur": "1.84", "product_code": None, "eligible": False},
    ]}


class SimilarityTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.u = importlib.import_module("custom_components.einkaufsliste.receipt_items")

    def test_tokens_drop_amounts_and_units(self):
        self.assertEqual(self.u.tokens("K-CLASSIC H-MILCH 3,5% 1L"), ["classic", "milch"])
        self.assertEqual(self.u.tokens("Müsli 500g"), ["muesli"])

    def test_abbreviation_and_compounds(self):
        self.assertGreaterEqual(self.u.similarity("Mineralwasser", "MINERALW. STILL"), 0.6)
        self.assertGreaterEqual(self.u.similarity("Milch", "K-CLASSIC H-MILCH 3,5%"), 0.9)
        self.assertGreaterEqual(self.u.similarity("Milch", "VOLLMILCH 1L"), 0.8)
        self.assertGreaterEqual(self.u.similarity("Mineralwasser", "MINERAL WASSER"), 1.0)

    def test_no_false_positive_for_prefix_words(self):
        self.assertLess(self.u.similarity("Milch", "MILCHREIS VANILLE"), 0.6)
        self.assertLess(self.u.similarity("Ei", "EIS VANILLE"), 0.6)
        self.assertEqual(self.u.similarity("", "X"), 0.0)


class SuggestTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.u = importlib.import_module("custom_components.einkaufsliste.receipt_items")

    def test_similarity_suggestions_unique_and_eligible_only(self):
        out = self.u.suggest(bon(), ["Milch", "Mineralwasser", "Pfand", "Bananen", "Brot"], {})
        by = {r["name"]: r for r in out}
        self.assertEqual(by["Milch"]["index"], 1)
        self.assertEqual(by["Milch"]["source"], "similar")
        self.assertEqual(by["Mineralwasser"]["index"], 0)
        self.assertIsNone(by["Pfand"]["index"])
        self.assertIsNone(by["Bananen"]["index"], "weight goods have no unit price")
        self.assertIsNone(by["Brot"]["index"])

    def test_remembered_beats_similarity_and_ean_is_filled(self):
        state = {"kaufland_receipt_text_item": {"mineralw. still 1,5l": "Wasser"},
                 "kaufland_receipt_text_ean": {"mineralw. still 1,5l": EAN}}
        out = self.u.suggest(bon(), ["Wasser", "Mineralwasser"], state)
        by = {r["name"]: r for r in out}
        self.assertEqual((by["Wasser"]["index"], by["Wasser"]["source"]), (0, "remembered"))
        self.assertEqual((by["Wasser"]["product_code"], by["Wasser"]["ean_source"]),
                         (EAN, "remembered"))
        self.assertIsNone(by["Mineralwasser"]["index"], "line already used")

    def test_item_ean_link_and_dedup_names(self):
        state = {"item_selections": {"milch": {"market": "dm", "product_code": EAN2}},
                 "kaufland_receipt_text_ean": {"k-classic h-milch 3,5%": EAN2}}
        out = self.u.suggest(bon(), ["Milch", " milch ", 3, ""], state)
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0]["index"], out[0]["source"]), (1, "ean"))
        self.assertEqual(out[0]["product_code"], EAN2)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            self.u.suggest({"items": "x"}, [], {})
        with self.assertRaises(ValueError):
            self.u.suggest(bon(), ["a"] * 301, {})


class ScanTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.u = importlib.import_module("custom_components.einkaufsliste.receipt_items")

    def test_remembered_ean_finds_line_and_item(self):
        state = {"kaufland_receipt_text_ean": {"mineralw. still 1,5l": EAN},
                 "kaufland_receipt_text_item": {"mineralw. still 1,5l": "Wasser"}}
        hit = self.u.match_scan(bon(), EAN, ["Wasser", "Milch"], state)
        self.assertEqual((hit["index"], hit["name"], hit["source"]), (0, "Wasser", "ean"))

    def test_product_name_fallback(self):
        hit = self.u.match_scan(bon(), EAN2, ["Milch", "Brot"], {},
                                product_name="Kaufland Haltbare Milch 3,5%")
        self.assertEqual((hit["index"], hit["name"]), (1, "Milch"))

    def test_unknown_scan(self):
        hit = self.u.match_scan(bon(), EAN2, ["Brot"], {})
        self.assertEqual((hit["index"], hit["name"]), (None, None))
        with self.assertRaises(ValueError):
            self.u.match_scan(bon(), "123", [], {})


class SaveTests(unittest.TestCase):
    def setUp(self):
        import_pure_module()
        self.u = importlib.import_module("custom_components.einkaufsliste.receipt_items")

    def save(self, prefs, rows, pending=None, fp=FP):
        return asyncio.run(self.u.async_save(prefs, pending or bon(), fp, json.dumps(rows)))

    def test_save_without_ean_shows_price_and_remembers(self):
        prefs = Prefs()
        res = self.save(prefs, [{"index": 0, "name": "Wasser", "price_eur": "0.59"}])
        self.assertEqual(res, {"saved": 1, "with_ean": 0})
        disk = prefs.store.disk
        self.assertEqual(disk["item_receipt_prices"]["wasser"][0]["price_eur"], "0.59")
        self.assertNotIn("receipt_prices", disk)
        self.assertEqual(disk["kaufland_receipt_text_item"], {"mineralw. still 1,5l": "Wasser"})
        self.assertEqual(disk["kaufland_receipt_hashes"], [FP])
        self.assertEqual(disk["item_selections"], {})
        price = self.u.latest_item_price(disk, "WASSER")
        self.assertEqual((price["status"], price["price_eur"], price["observed_date"]),
                         ("priced", "0.59", "2026-10-26"))
        # Next bon: same text is suggested for the same name.
        out = self.u.suggest(bon(), ["Wasser"], disk)
        self.assertEqual((out[0]["index"], out[0]["source"]), (0, "remembered"))

    def test_save_with_ean_feeds_archive_and_selection(self):
        prefs = Prefs()
        self.save(prefs, [{"index": 1, "name": "Milch", "product_code": EAN, "price_eur": "1.09"}])
        disk = prefs.store.disk
        self.assertEqual(disk["receipt_prices"][0]["product_code"], EAN)
        self.assertEqual(disk["item_selections"]["milch"]["product_code"], EAN)
        self.assertEqual(disk["item_selections"]["milch"]["product_source"], "receipt")
        self.assertEqual(disk["kaufland_receipt_text_ean"], {"k-classic h-milch 3,5%": EAN})

    def test_manual_product_choice_is_not_overwritten(self):
        prefs = Prefs({"item_selections": {"milch": {"market": "dm", "product_code": EAN2,
                                                     "product_source": "dm_catalog"}}})
        self.save(prefs, [{"index": 1, "name": "Milch", "product_code": EAN, "price_eur": "1.09"}])
        self.assertEqual(prefs.data["item_selections"]["milch"]["product_code"], EAN2)

    def test_price_rules(self):
        for pending, price, ok in ((bon(), "0.59", True), (bon(), "0.50", False),
                                   (bon(True), "0.50", True), (bon(True), "0.60", False),
                                   (bon(True), "0", False), (bon(), "0.591", False)):
            with self.subTest(manual=pending["manual_price_required"], price=price):
                prefs = Prefs()
                rows = [{"index": 0, "name": "Wasser", "price_eur": price}]
                if ok:
                    self.save(prefs, rows, pending)
                    self.assertEqual(prefs.data["item_receipt_prices"]["wasser"][0]["discounted"],
                                     price != "0.59")
                else:
                    with self.assertRaises(ValueError):
                        self.save(prefs, rows, pending)
                    self.assertIsNone(prefs.store.disk)

    def test_invalid_assignments_never_write(self):
        cases = [
            [], [{"index": 2, "name": "Pfand"}], [{"index": 4, "name": "Bananen"}],
            [{"index": 0, "name": ""}], [{"index": 0, "name": "W", "product_code": "123"}],
            [{"index": 0, "name": "A"}, {"index": 0, "name": "B"}],
            [{"index": 0, "name": "A"}, {"index": 1, "name": "a"}],
            [{"index": 9, "name": "A"}], [{"index": 0, "name": "A", "extra": 1}],
        ]
        for rows in cases:
            with self.subTest(rows=rows):
                prefs = Prefs()
                with self.assertRaises(ValueError):
                    self.save(prefs, rows)
                self.assertIsNone(prefs.store.disk)

    def test_duplicate_bon_and_failed_disk(self):
        prefs = Prefs()
        row = [{"index": 0, "name": "Wasser"}]
        prefs.store.fail_next = True
        with self.assertRaises(OSError):
            self.save(prefs, row)
        self.assertEqual(prefs.data, {"choices": {}})
        self.save(prefs, row)
        with self.assertRaises(ValueError):
            self.save(prefs, row)

    def test_history_is_bounded(self):
        prefs = Prefs()
        for n in range(self.u.MAX_PER_ITEM + 3):
            self.save(prefs, [{"index": 0, "name": "Wasser"}], fp=f"{n:064x}")
        self.assertEqual(len(prefs.data["item_receipt_prices"]["wasser"]), self.u.MAX_PER_ITEM)

    def test_reset_clears_item_prices(self):
        reset = importlib.import_module("custom_components.einkaufsliste.price_reset")
        self.assertIn(self.u.ITEM_PRICES, reset.RESET_KEYS)


if __name__ == "__main__":
    unittest.main()
