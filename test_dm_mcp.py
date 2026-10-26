"""Pure dm MCP result tests; no external requests or HA installation."""
import importlib
import pathlib
import sys
import types
import unittest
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


if __name__ == "__main__":
    unittest.main()
