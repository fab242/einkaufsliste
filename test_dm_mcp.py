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


if __name__ == "__main__":
    unittest.main()
