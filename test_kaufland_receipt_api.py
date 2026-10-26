"""Offline tests for disabled unofficial Kaufland JSON adapter; no API/login."""
import asyncio
import importlib
import unittest

from test_ha_price_feed import import_pure_module


def api():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.kaufland_receipt_api")


def payload():
    return [{
        "id": "private-receipt-id-not-to-store", "currency": "EUR",
        "timestamp": "2026-10-26T12:00:00Z",
        "positions": [
            {"name": "Milch", "gtin": "4006381333931",
             "quantity": 2, "total": 298, "unitPrice": 149},
            {"name": "Pfandflasche", "gtin": "4006381333931",
             "quantity": 1, "total": 25},
            {"name": "Artikel ohne EAN", "gtin": "nicht-bestätigt",
             "quantity": 1, "total": 199},
        ],
        "refundPositions": [{"name": "Leergut", "gtin": "4006381333931",
                             "quantity": 1, "total": -25}],
    }]


class KauflandReceiptApiTests(unittest.IsolatedAsyncioTestCase):
    def test_synthetic_payload_is_bounded_and_sanitized(self):
        rows = api().normalize_transactions(payload())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["purchased_on"], "2026-10-26")
        items = rows[0]["products"]
        self.assertEqual(items[0]["price_eur"], "1.49")
        self.assertEqual(items[0]["product_code"], "4006381333931")
        self.assertEqual(items[1]["excluded"], True)
        self.assertEqual(items[2]["product_code"], "")
        self.assertEqual(items[3]["excluded"], True)
        self.assertNotIn("id", rows[0])
        self.assertNotIn("private-receipt-id-not-to-store", str(rows))

    async def test_disabled_adapter_refuses_network_transport(self):
        called = 0
        async def fake_transport(*, limit):
            nonlocal called
            called += 1
            return payload()
        adapter = api().KauflandReceiptApiAdapter()
        with self.assertRaises(PermissionError):
            await adapter.fetch_with_transport(fake_transport)
        self.assertEqual(called, 0)
        # Explicitly injected synthetic transport is test-only; no built-in HTTP.
        adapter = api().KauflandReceiptApiAdapter(enabled=True)
        got = await adapter.fetch_with_transport(fake_transport, limit=2)
        self.assertEqual(len(got), 1)
        self.assertEqual(called, 1)
        with self.assertRaises(ValueError):
            await adapter.fetch_with_transport(fake_transport, limit=0)
        self.assertEqual(called, 1)

    def test_reject_wrong_currency_shape_dates_and_cent_values(self):
        m = api()
        cases = [
            [{"currency": "PLN", "timestamp": "2026-10-26", "positions": []}],
            [{"currency": "EUR", "timestamp": "2100-10-26", "positions": []}],
            [{"currency": "EUR", "timestamp": "2026-10-26", "positions": ["foo"]}],
            [{"currency": "EUR", "timestamp": "2026-10-26",
              "positions": [{"name": "Milch", "quantity": 1, "total": 1.5}]}],
            [{"currency": "EUR", "timestamp": "2026-10-26",
              "positions": [{"name": "Milch", "quantity": 0, "total": 149}]}],
            [{}] * 21,
        ]
        for row in cases:
            with self.subTest(item=str(row)[:90]), self.assertRaises(ValueError):
                m.normalize_transactions(row)


if __name__ == "__main__":
    unittest.main()
