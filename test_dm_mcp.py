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


if __name__ == "__main__":
    unittest.main()
