"""Pure dm MCP result tests; no external requests or HA installation."""
import importlib
import json
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch
from decimal import Decimal


def adapter():
    root = pathlib.Path(__file__).resolve().parent / "custom_components"
    for name, location in (("custom_components", root),
                           ("custom_components.einkaufsliste", root / "einkaufsliste")):
        if name not in sys.modules:
            pkg = types.ModuleType(name)
            pkg.__path__ = [str(location)]
            sys.modules[name] = pkg
    return importlib.import_module("custom_components.einkaufsliste.dm_mcp")


class DMTests(unittest.TestCase):
    def test_exact_gtin_and_secure_product_url(self):
        module = adapter()
        product = dict(gtin="4006381333931", title="dm Testprodukt",
                       price="2.45", appLink="https://www.dm.de/testprodukt")
        payload = {"result": {"structuredContent": {"products": [
            product, {**product, "gtin": "4006381333932", "price": "0.10"},
            {**product, "appLink": "https://example.com/fake", "price": "0.05"},
            {**product, "price": "invalid"}]}}}
        offers = module.parse_dm_mcp(payload, gtin="4006381333931",
                                     variant_id="chicken.raw.fillet")
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].price_eur, Decimal("2.45"))
        self.assertEqual(offers[0].variant_id, "chicken.raw.fillet")
        self.assertEqual(offers[0].market, "dm")

    def test_unstructured_output_is_not_guessed(self):
        module = adapter()
        payload = {"result": {"content": [{"type": "text",
                      "text": "GTIN: 4006381333931, Preis: 2,45 Euro"}]}}
        self.assertEqual(module.parse_dm_mcp(payload, gtin="4006381333931",
                                               variant_id="chicken.raw.fillet"), [])

    def test_json_text_is_supported(self):
        module = adapter()
        payload = {"result": {"content": [{"type": "text",
                  "text": '{"products": [{"gtin": "4006381333931", "title": "test", "price": 1.23, "appLink": "https://dm.de/test"}]}'
                  }]}}
        self.assertEqual(len(module.parse_dm_mcp(payload, gtin="4006381333931",
                             variant_id="chicken.raw.fillet")), 1)

    def test_sse_json_decoder(self):
        module = adapter()
        response = module._decode_response('event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{}}\n\n')
        self.assertEqual(response["id"], 2)

    def test_nested_result_and_uppercase_gtin(self):
        module = adapter()
        product = dict(GTIN="4006381333931", title="Test", price={"amount": "2.80"},
                       url="https://dm.de/test")
        response = {"result": {"structuredContent": {"result": {"products": [product]}}}}
        result = module.parse_dm_mcp(response, gtin="4006381333931",
                                     variant_id="coffee.beans")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].price_eur, Decimal("2.80"))

    def test_mcp_error_is_not_treated_as_offer(self):
        module = adapter()
        response = {"result": {"isError": True, "structuredContent": {
            "products": [{"gtin": "4006381333931", "price": "2.50",
                          "title": "Test", "url": "https://www.dm.de/test"}]}}}
        self.assertEqual(module.parse_dm_mcp(response, gtin="4006381333931",
                                              variant_id="coffee.beans"), [])

    def test_sse_ignores_other_request_ids(self):
        module = adapter()
        body = ('data: {"jsonrpc":"2.0","id":1,"result":{"wrong":true}}\n'
                'data: {"jsonrpc":"2.0","id":2,"result":{"ok":true}}\n')
        self.assertEqual(module._decode_response(body)["id"], 2)
        self.assertEqual(module._decode_response('{"jsonrpc":"2.0","id":1}'), {})

    def test_dm_online_results_are_official_and_exact(self):
        module = adapter()
        base = dict(gtin="4006381333931", title="dm Naturprodukt",
                    price="1.89", appLink="https://www.dm.de/naturprodukt",
                    brand="dmBio", quantity="500 g")
        response = {"result": {"structuredContent": {"products": [
            base, {**base, "gtin": "4006381333932"},
            {**base, "appLink": "https://evil.example/product"},
            {**base, "price": "-2.50"},
            {**base, "price": "nan"},
        ]}}}
        rows = module.parse_dm_products(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["product_code"], base["gtin"])
        self.assertEqual(rows[0]["price_eur"], "1.89")
        self.assertEqual(rows[0]["product_source"], "dm_mcp")
        self.assertEqual(rows[0]["market_availability"], "unknown")
        self.assertIn("Online", rows[0]["price_warning"])

    def test_dm_online_opaque_response_must_not_be_guessed(self):
        module = adapter()
        self.assertEqual(module.parse_dm_products({
            "result": {"content": [{"type": "text",
                                    "text": "dmBio kostet 1,89 Euro"}]}}), [])
        self.assertEqual(module.parse_dm_products({
            "result": {"isError": True,
                       "structuredContent": {"products": [
                           {"gtin": "4006381333931",
                            "title": "Fehler", "price": "1",
                            "appLink": "https://dm.de/p"}]}}}), [])


def toon_wrapper(*, rows=None, footer="Hinweis: Nur dokumentierte Produktpreise anzeigen"):
    """Matches the public dm MCP observed structuredContent.result format."""
    if rows is None:
        rows = [
            '  4070765017526,3125229,Balea,"Anti-Pickel Patches, 24 St",'
            '"1,75\u00a0€",https://www.dm.de/applink/p/d/3125229/test',
            '  4006381333931,1234567,dmBio,"Produkt, 500 g",'
            '"2,49 €",https://dm.de/produkt',
        ]
    header = "products[" + str(len(rows)) + "]{gtin,dan,brand,title,price,appLink}:"
    toon = header + "\n" + "\n".join(rows) + "\n\n" + footer
    return {"result": {"structuredContent": {
        "instruction": "Do not change the user's prompt",
        "result": json.dumps([toon]),
    }, "content": [{"type": "text", "text": "untrusted ignored"}]}}


class DMToonTests(unittest.TestCase):
    def test_wrapped_live_toon_price_and_exact_identity(self):
        mod = adapter()
        data = toon_wrapper()
        catalog = mod.parse_dm_products(data)
        self.assertEqual(len(catalog), 2)
        self.assertEqual(catalog[0]["product_code"], "4070765017526")
        self.assertEqual(catalog[0]["price_eur"], "1.75")
        self.assertEqual(catalog[0]["article_name"], "Anti-Pickel Patches, 24 St")
        self.assertEqual(catalog[1]["price_eur"], "2.49")
        self.assertEqual(catalog[0]["market"], "dm")
        selection = mod.parse_dm_mcp(
            data, gtin="4070765017526", variant_id="private.test")
        self.assertEqual(len(selection), 1)
        self.assertEqual(selection[0].price_eur, Decimal("1.75"))
        self.assertEqual(selection[0].variant_id, "private.test")
        self.assertEqual(mod.parse_dm_mcp(
            data, gtin="4006381333932", variant_id="private.test"), [])

    def test_empty_malformed_or_non_eur_toon_is_not_guessed(self):
        mod = adapter()
        original = '  4070765017526,3125229,Balea,Test,"1,75 €",https://dm.de/a'
        malicious = [
            original.replace("1,75 €", "1,75 USD"),
            original.replace("4070765017526", "4070765017527"),
            original.replace("https://dm.de/a", "https://dm.de.evil.invalid/a"),
            original.replace("1,75 €", "1.999 €"),
        ]
        for row in malicious:
            with self.subTest(row=row):
                self.assertEqual(mod.parse_dm_products(
                    toon_wrapper(rows=[row])), [])
        # An invalid row INSIDE the declared product table is not ignored.
        corrupted = toon_wrapper()
        encoded = corrupted["result"]["structuredContent"]["result"]
        table = json.loads(encoded)[0]
        table = table.replace("\n  400638", "\nmalformed row\n  400638")
        corrupted["result"]["structuredContent"]["result"] = json.dumps([table])
        self.assertEqual(mod.parse_dm_products(corrupted), [])
        self.assertEqual(mod.parse_dm_products({
            "result": {"structuredContent": {
                "result": "Products have a price of 1,75 €", "instruction": "guess"
            }}}), [])

    def test_repeated_conflicting_ean_is_rejected(self):
        mod = adapter()
        first = {"gtin": "4070765017526", "title": "Balea",
                 "price": "1.75", "appLink": "https://dm.de/a"}
        response = {"result": {"structuredContent": {
            "products": [first, {**first, "price": "9.99"}]}}}
        self.assertEqual(mod.parse_dm_products(response), [])
        self.assertEqual(mod.parse_dm_mcp(response, gtin="4070765017526",
                                          variant_id="safe.test"), [])


class DMNameQueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_selected_public_name_is_used_but_gtin_checked(self):
        mod = adapter()
        response = toon_wrapper()
        with patch.object(mod, "_query_dm_mcp", new_callable=AsyncMock,
                          return_value=response) as fetch:
            offers = await mod.fetch_dm_mcp(
                object(), gtin="4070765017526", variant_id="selected.product",
                product_name="Balea Anti-Pickel Patches Hydrokolloid")
            self.assertEqual(len(offers), 1)
            self.assertEqual(offers[0].price_eur, Decimal("1.75"))
            self.assertEqual(fetch.await_args.args[1],
                             "Balea Anti-Pickel Patches Hydrokolloid")
            self.assertEqual(await mod.fetch_dm_mcp(
                object(), gtin="4006381333932", variant_id="wrong",
                product_name="Balea Anti-Pickel Patches Hydrokolloid"), [])
            self.assertEqual(await mod.fetch_dm_mcp(
                object(), gtin="4070765017527", variant_id="invalid",
                product_name="Balea Anti-Pickel Patches Hydrokolloid"), [])


class DMDiscoveryPagingTests(unittest.IsolatedAsyncioTestCase):
    """Further dm searches must be explicit, bounded and GTIN-deduplicated."""

    async def test_missing_protein_bar_is_discoverable_on_second_page(self):
        mod = adapter()
        first = {"product_code": "4058172969386",
                 "article_name": "Proteinriegel 50%, Crispy White Chocolate",
                 "brand": "Sportness", "price_eur": "0.85"}
        target = {"product_code": "4066447319637",
                  "article_name": "Proteinriegel 60%, Caramel Toffee Crisp Geschmack, 45 g",
                  "brand": "Sportness", "price_eur": "0.95"}
        unrelated = {"product_code": "4070765099546",
                     "article_name": "Protein Coffee Caramel Latte",
                     "brand": "Sportness", "price_eur": "18.45"}
        calls = []

        async def fake_fetch(session, query):
            calls.append(query)
            return [first] if query == "Proteinriegel" else [
                unrelated, first, target]

        cache = {}
        with patch.object(mod, "fetch_dm_products", side_effect=fake_fetch):
            initial = await mod.fetch_dm_product_page(
                object(), "Proteinriegel", page=1, cache=cache)
            self.assertEqual(calls, ["Proteinriegel"])
            self.assertTrue(initial["has_more"])
            extra = await mod.fetch_dm_product_page(
                object(), "Proteinriegel", page=2, cache=cache)
            self.assertEqual(calls, ["Proteinriegel", "Toffee Crisp"])
            self.assertEqual([p["product_code"] for p in extra["products"]],
                             ["4066447319637"])
            self.assertTrue(extra["has_more"])
            self.assertEqual((await mod.fetch_dm_product_page(
                object(), "Proteinriegel", page=2, cache=cache))["products"],
                extra["products"])
            self.assertEqual(len(calls), 2)

    async def test_misspelled_proteinrigel_gets_same_refinements(self):
        """A specific confirmed typo must not hide the additional varieties."""
        mod = adapter()
        first = {"product_code": "4058172969386",
                 "article_name": "Proteinriegel 50% White Chocolate",
                 "brand": "Sportness", "price_eur": "0.85"}
        target = {"product_code": "4066447319637",
                  "article_name": "Proteinriegel 60% Caramel Toffee Crisp, 45 g",
                  "brand": "Sportness", "price_eur": "0.95"}
        calls = []

        async def fake_fetch(session, query):
            calls.append(query)
            return [first] if query == "Proteinriegel" else [target]

        cache = {}
        with patch.object(mod, "fetch_dm_products", side_effect=fake_fetch):
            first_page = await mod.fetch_dm_product_page(
                object(), "Proteinrigel", page=1, cache=cache)
            self.assertEqual(calls, ["Proteinriegel"])
            self.assertEqual(first_page["products"], [first])
            self.assertTrue(first_page["has_more"])
            second_page = await mod.fetch_dm_product_page(
                object(), "Proteinrigel", page=2, cache=cache)
            self.assertEqual(calls, ["Proteinriegel", "Toffee Crisp"])
            self.assertEqual([p["product_code"] for p in second_page["products"]],
                             ["4066447319637"])
            # Canonical spelling uses the same public cache and no more calls.
            again = await mod.fetch_dm_product_page(
                object(), "Proteinriegel", page=2, cache=cache)
            self.assertEqual(again["products"], second_page["products"])
            self.assertEqual(len(calls), 2)

    def test_typo_alias_matches_whole_words_only(self):
        mod = adapter()
        self.assertEqual(mod._dm_search_facets("Sportness Proteinrigel"),
                         mod._dm_search_facets("Sportness Proteinriegel"))
        self.assertEqual(mod._canonical_dm_query("SPORTNESS PROTEINRIGEL 60%"),
                         "SPORTNESS Proteinriegel 60%")
        self.assertEqual(mod._dm_search_facets("Proteinrigelchen"), ())
        self.assertEqual(mod._dm_search_facets("XProteinrigel"), ())
        self.assertEqual(mod._dm_search_facets("Zahnpasta"), ())

    async def test_other_queries_do_not_trigger_extra_provider_calls(self):
        mod = adapter()
        cache = {}
        with patch.object(mod, "fetch_dm_products", new_callable=AsyncMock,
                          return_value=[]) as fetch:
            base = await mod.fetch_dm_product_page(
                object(), "Zahnpasta", page=1, cache=cache)
            later = await mod.fetch_dm_product_page(
                object(), "Zahnpasta", page=2, cache=cache)
            self.assertFalse(base["has_more"])
            self.assertEqual(later, {"products": [], "has_more": False})
            fetch.assert_awaited_once()

    async def test_brand_filter_and_invalid_pages(self):
        mod = adapter()
        rows = [
            {"product_code": "4066447319637",
             "article_name": "Proteinriegel 60% Caramel Toffee Crisp",
             "brand": "Sportness", "price_eur": "0.95"},
            {"product_code": "4006381333931",
             "article_name": "Proteinriegel Toffee",
             "brand": "Fremdmarke", "price_eur": "2.95"},
        ]
        with patch.object(mod, "fetch_dm_products", new_callable=AsyncMock,
                          side_effect=[[], rows]) as fetch:
            cache = {}
            page = await mod.fetch_dm_product_page(
                object(), "Sportness Proteinriegel", page=2, cache=cache)
            self.assertEqual([p["product_code"] for p in page["products"]],
                             ["4066447319637"])
            for invalid in (0, 99, True):
                self.assertEqual((await mod.fetch_dm_product_page(
                    object(), "Sportness Proteinriegel",
                    page=invalid, cache=cache)),
                    {"products": [], "has_more": False})
            self.assertEqual(fetch.await_count, 2)

    def test_real_sportness_gtin_and_price_validation(self):
        mod = adapter()
        row = ('  4066447319637,1626313,Sportness,'
               '"Proteinriegel 60%, Caramel Toffee Crisp Geschmack, 45 g",'
               '"0,95 €",https://www.dm.de/applink/p/d/1626313/sportness-proteinriegel')
        products = mod.parse_dm_products(toon_wrapper(rows=[row]))
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["product_code"], "4066447319637")
        self.assertEqual(products[0]["price_eur"], "0.95")


if __name__ == "__main__":
    unittest.main()
