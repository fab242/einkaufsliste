"""Offline tests for broad, non-store-specific catalogue search and caching."""
import asyncio
from unittest.mock import patch
import importlib
import unittest

from test_ha_price_feed import import_pure_module

A = "4006381333931"
B = "3017620422003"


def adapter():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.off_catalog")


def picker():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.product_picker")


def items():
    return {
        "products": [
            {"code": A, "product_name_de": "Natürliches Mineralwasser",
             "brands": "Bergquelle", "quantity": "1,5 l",
             "categories": "Wasser, Mineralwasser"},
            {"code": B, "product_name": "Stilles Wasser",
             "brands": "Quelle", "quantity": "0,5 l",
             "categories_tags": ["de:Wasser", "en:waters"]},
            {"code": "4006381333932", "product_name": "Wasser",
             "brands": "Ungültig"},
            {"code": "123", "product_name": "Wasser ohne EAN"},
            {"code": A, "product_name": "Dublette Wasser"},
            {"code": "12345670", "product_name": "Kartoffelsalat",
             "categories_tags": ["en:potatoes"]},
            {"code": None, "product_name": "Wasser"},
        ]
    }


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    def raise_for_status(self):
        return None

    async def json(self, **_kwargs):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse(self.payload)


class BroadCatalogTests(unittest.TestCase):
    def test_category_product_brand_and_ean_no_prices(self):
        mod = adapter()
        results = mod.parse_catalog(items(), "Wasser")
        self.assertEqual({p["product_code"] for p in results}, {A, B})
        self.assertEqual(results[0]["product_source"], "open_food_facts")
        self.assertEqual(results[0]["price_eur"], None)
        self.assertEqual(results[0]["market_availability"], "unknown")
        self.assertEqual(results[0]["quantity"], "1,5 l")
        self.assertEqual(mod.parse_catalog(items(), "Mehl"), [])

    def test_fail_closed_malformed_response(self):
        mod = adapter()
        for payload in (None, {}, {"products": "not-list"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                mod.parse_catalog(payload, "Wasser")

    def test_only_confirmed_exact_ean_can_be_saved_with_market(self):
        mod, product_picker = adapter(), picker()
        results = mod.parse_catalog(items(), "Wasser")
        lookup = {p["product_code"]: p for p in results}.get
        selected = product_picker.validate_catalog_selection(
            "Wasser", "kaufland", A, lookup)
        self.assertEqual(selected["product_code"], A)
        self.assertEqual(selected["market"], "kaufland")
        self.assertEqual(selected["article_name"], "Natürliches Mineralwasser")
        self.assertEqual(selected["quantity_label"], "1,5 l")
        self.assertEqual(
            product_picker.validate_catalog_selection("Wasser", "dm", B, lookup)["market"],
            "dm")
        for code in ("4006381333932", "12345670", "00123"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                product_picker.validate_catalog_selection("Wasser", "kaufland", code, lookup)
        with self.assertRaises(ValueError):
            product_picker.validate_catalog_selection("Wasser", "unbekannt", A, lookup)

    def test_cached_search_no_requests_per_keystroke(self):
        mod = adapter()

        async def run():
            search = mod.CatalogSearch()
            session = FakeSession(items())
            first = await search.search(session, "Wasser")
            second = await search.search(session, "  WASSER ")
            self.assertEqual(first, second)
            self.assertEqual(len(first["products"]), 2)
            self.assertFalse(first["has_more"])
            self.assertEqual(len(session.calls), 1)
            url, kwargs = session.calls[0]
            self.assertEqual(url, mod.SEARCH_URL)
            self.assertEqual(kwargs["params"]["search_terms"], "Wasser")
            self.assertEqual(kwargs["params"]["page"], 1)
            self.assertFalse(kwargs["allow_redirects"])
            self.assertTrue(kwargs["headers"]["User-Agent"])
            self.assertEqual(search.selected_product(A)["product_code"], A)
            self.assertIsNone(search.selected_product("invalid"))

        asyncio.run(run())

    def test_pagination_and_source_has_more(self):
        mod = adapter()
        payload = {**items(), "count": 850}

        async def run():
            search = mod.CatalogSearch()
            session = FakeSession(payload)
            with patch.object(mod, "MIN_REQUEST_INTERVAL", 0):
                page1 = await search.search(session, "Wasser", page=1)
                page2 = await search.search(session, "Wasser", page=2)
            self.assertTrue(page1["has_more"])
            self.assertTrue(page2["has_more"])
            self.assertEqual(session.calls[1][1]["params"]["page"], 2)
            self.assertEqual(len(session.calls), 2)
            self.assertEqual((await search.search(session, "Wasser", page=2)),
                             page2)

        asyncio.run(run())

    def test_two_explicit_queries_can_be_searched(self):
        mod = adapter()

        async def run():
            search = mod.CatalogSearch()
            session = FakeSession(items())
            await search.search(session, "Wasser")
            await search.search(session, "Mineralwasser")
            self.assertEqual(len(session.calls), 2)

        with patch.object(mod, "MIN_REQUEST_INTERVAL", 0):
            asyncio.run(run())

    def test_error_does_not_save_untrusted_products(self):
        mod = adapter()

        async def run():
            search = mod.CatalogSearch()
            session = FakeSession({"error": "down"})
            with self.assertRaises(LookupError):
                await search.search(session, "Wasser")
            self.assertIsNone(search.selected_product(A))
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
