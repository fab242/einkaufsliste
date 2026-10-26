"""Fully offline synthetic German Kaufland PDF and API safety regressions."""
import importlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from test_ha_price_feed import import_pure_module

import_pure_module()
parser = importlib.import_module("custom_components.einkaufsliste.kaufland_receipt")
api = importlib.import_module("custom_components.einkaufsliste.kaufland_receipt_api")
existing = importlib.import_module("custom_components.einkaufsliste.receipt_prices")

TEXT = """Kaufland - Musterstrasse 1
Preis EUR
Wasser Still 2 * 1,49 2,98 B
Kaffee 3,49 B
Pfand Einweg 0,25 B
Leergut Einweg -0,25 B
Zwischensumme 6,47
K Card XTRA Rabatt -0,50
Summe 5,97
Datum: 25.10.2026 Zeit: 12:35:12
Filiale: 5233 Kasse: 5
Bon: 12345
Kartennummer: 99999999
"""
NO_DISCOUNT = TEXT.replace("Zwischensumme 6,47\nK Card XTRA Rabatt -0,50\nSumme 5,97",
                           "Summe 6,47")


def decoded(text=TEXT):
    return parser.parse_kaufland_text(text, today=date(2026, 10, 26))


class KauflandPdfTests(unittest.TestCase):
    def test_sum_discount_refund_and_privacy(self):
        got = decoded()
        self.assertEqual(got["sum_eur"], "5.97")
        self.assertEqual(got["discount_eur"], "-0.50")
        self.assertTrue(got["manual_price_required"])
        self.assertEqual(len(got["items"]), 4)
        self.assertFalse(got["items"][2]["eligible"])
        self.assertFalse(got["items"][3]["eligible"])
        self.assertNotIn("99999999", json.dumps(got))
        self.assertNotIn("Musterstrasse", json.dumps(got))
        self.assertEqual(len(got["fingerprint"]), 64)
        self.assertEqual(decoded()["fingerprint"], got["fingerprint"])
        self.assertNotIn("12345", got["fingerprint"])

    def test_price_confirmation_and_existing_store_contract(self):
        got = decoded(NO_DISCOUNT)
        rows = parser.confirmed_rows(got, [
            {"index": 0, "product_code": "4006381333931", "price_eur": "1.49"},
        ])
        self.assertEqual(rows, [{
            "product_code": "4006381333931",
            "market": "kaufland", "purchased_on": "2026-10-25",
            "price_eur": "1.49", "discounted": False, "store_label": "",
        }])
        self.assertEqual(existing.parse_receipt_import(json.dumps(rows),
                          today=date(2026, 10, 26)), rows)
        with self.assertRaises(ValueError):
            parser.confirmed_rows(got, [{
                "index": 0, "product_code": "4006381333931",
                "price_eur": "0.99",
            }])
        with self.assertRaises(ValueError):
            parser.confirmed_rows(got, [{
                "index": 3, "product_code": "4006381333931",
                "price_eur": "0.25",
            }])

    def test_discount_requires_checked_final_paid_price(self):
        got = decoded()
        rows = parser.confirmed_rows(got, [{
            "index": 1, "product_code": "4006381333931", "price_eur": "3.19",
        }])
        self.assertEqual(rows[0]["price_eur"], "3.19")
        self.assertTrue(rows[0]["discounted"])
        for price in ["3.50", "-1.00", "0", "NaN", "3.195"]:
            with self.subTest(price=price), self.assertRaises(ValueError):
                parser.confirmed_rows(got, [{
                    "index": 1, "product_code": "4006381333931",
                    "price_eur": price,
                }])

    def test_no_identity_guess_and_duplicate_confirmation(self):
        got = decoded()
        self.assertIsNone(got["items"][0]["product_code"])
        with self.assertRaises(ValueError):
            parser.confirmed_rows(got, [{
                "index": 0, "product_code": "4006381333932",
                "price_eur": "1.49",
            }])
        with self.assertRaises(ValueError):
            parser.confirmed_rows(got, [
                {"index": 0, "product_code": "4006381333931", "price_eur": "1.49"},
                {"index": 0, "product_code": "4006381333931", "price_eur": "1.49"},
            ])

    def test_reject_non_kaufland_tampered_totals_and_missing_identifiers(self):
        for text in (
            TEXT.replace("Kaufland", "Discounter"),
            TEXT.replace("Summe 5,97", "Summe 9,97"),
            TEXT.replace("2 * 1,49 2,98", "2 * 1,49 1,98"),
            TEXT.replace("Bon: 12345", ""),
            TEXT.replace("Filiale: 5233 Kasse: 5", ""),
            TEXT.replace("25.10.2026", "27.10.2026"),
            TEXT.replace("25.10.2026", "25.13.2026"),
            TEXT.replace("Preis EUR", "Preis USD"),
        ):
            with self.subTest(fragment=text[-90:]), self.assertRaises(ValueError):
                decoded(text)

    def test_limit_and_pdf_binary_rejection(self):
        for bad in (b"NOTPDF", b"%PDF-" + b"z" * parser.MAX_PDF_BYTES):
            with self.assertRaises(ValueError):
                parser.extract_pdf_text(bad)
        with self.assertRaises(ValueError):
            parser.parse_kaufland_text("X" * (parser.MAX_TEXT_CHARS + 1))
        with self.assertRaises(ValueError):
            parser.parse_kaufland_text(TEXT.replace("Wasser Still", "x" * 101))

    def test_pdf_pages_are_bounded_without_remote_io(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        for _ in range(parser.MAX_PAGES + 1):
            writer.add_blank_page(width=300, height=300)
        buf = io.BytesIO()
        writer.write(buf)
        with self.assertRaises(ValueError):
            parser.extract_pdf_text(buf.getvalue())
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=300)
        buf = io.BytesIO()
        writer.write(buf)
        with self.assertRaises(ValueError):
            parser.extract_pdf_text(buf.getvalue())


class KauflandApiTests(unittest.TestCase):
    def test_api_always_disabled_even_with_credentials(self):
        self.assertIs(api.ENABLED, False)
        with self.assertRaises(RuntimeError):
            api.fetch_receipts(email="test@example.invalid", token="fake", country="DE")

    def test_synthetic_bounded_eur_contract(self):
        code = "4006381333931"
        payload = {"transactions": [{
            "country": "DE", "currency": "EUR",
            "positions": [{"name": "Test", "quantity": 2,
                           "quantityUnit": "ST", "gtin": code,
                           "unitPrice": 149, "total": 298}],
            "refundPositions": [], "saving": 0,
        }]}
        result = api.normalize_synthetic_response(payload)
        self.assertEqual(result[0]["positions"][0]["gross_unit_eur"], "1.49")
        self.assertEqual(result[0]["positions"][0]["product_code"], code)
        self.assertTrue(result[0]["positions"][0]["requires_manual_confirmation"])
        self.assertNotIn("password", json.dumps(result))
        for variant in (
            {**payload, "transactions": [{**payload["transactions"][0],
                                               "country": "PL"}]},
            {**payload, "transactions": [{**payload["transactions"][0],
                                               "currency": "PLN"}]},
            {**payload, "transactions": [{**payload["transactions"][0],
                                               "positions": [{**payload["transactions"][0]["positions"][0],
                                                              "total": 297}]}]},
            {**payload, "transactions": [{**payload["transactions"][0],
                                               "positions": [{**payload["transactions"][0]["positions"][0],
                                                              "unitPrice": 1.49}]}]},
            {"transactions": [payload["transactions"][0]] * 21},
        ):
            with self.subTest(variant=str(variant)[:80]), self.assertRaises(ValueError):
                api.normalize_synthetic_response(variant)

    def test_no_price_guess_for_incorrect_ean(self):
        result = api.normalize_synthetic_response({"transactions": [{
            "country": "DE", "currency": "EUR",
            "positions": [{"name": "Test", "quantity": 1,
                           "gtin": "wrong", "unitPrice": 150, "total": 150}],
        }]})
        self.assertIsNone(result[0]["positions"][0]["product_code"])


class KauflandCliTests(unittest.TestCase):
    def _cli(self):
        spec = importlib.util.spec_from_file_location(
            "kaufland_cli_local",
            pathlib.Path(__file__).resolve().parent /
            "tools" / "kaufland_receipt_import.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_explicit_confirmation_private_export_and_duplicate_ledger(self):
        cli = self._cli()
        with tempfile.TemporaryDirectory() as folder:
            pdf = pathlib.Path(folder) / "synthetischer-bon.pdf"
            pdf.write_bytes(b"%PDF-synthetic-test")
            out = pathlib.Path(folder) / "import.json"
            ledger = pathlib.Path(folder) / "dedup.json"
            answers = iter(("4006381333931", "1.49", "", "IMPORTIEREN"))
            with patch.object(cli.parser, "parse_kaufland_pdf",
                              return_value=decoded(NO_DISCOUNT)):
                self.assertTrue(cli.process(
                    pdf, out, ledger, input_fn=lambda prompt: next(answers),
                    print_fn=lambda *args: None))
                rows = json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["product_code"], "4006381333931")
                self.assertNotIn("Kartennummer", out.read_text())
                self.assertNotIn("Wasser Still", out.read_text())
                self.assertEqual(len(json.loads(ledger.read_text())), 1)
                with self.assertRaisesRegex(ValueError, "bereits exportiert"):
                    cli.process(pdf, pathlib.Path(folder) / "another.json",
                                ledger, input_fn=lambda p: "X",
                                print_fn=lambda *args: None)

    def test_no_export_without_exact_confirmation(self):
        cli = self._cli()
        with tempfile.TemporaryDirectory() as folder:
            pdf = pathlib.Path(folder) / "test.pdf"
            pdf.write_bytes(b"%PDF-synthetic-test")
            out = pathlib.Path(folder) / "import.json"
            ledger = pathlib.Path(folder) / "ledger.json"
            answers = iter(("4006381333931", "1.49", "", "nein"))
            with patch.object(cli.parser, "parse_kaufland_pdf",
                              return_value=decoded(NO_DISCOUNT)):
                self.assertFalse(cli.process(
                    pdf, out, ledger, input_fn=lambda p: next(answers),
                    print_fn=lambda *args: None))
            self.assertFalse(out.exists())
            self.assertFalse(ledger.exists())

    def test_no_export_without_valid_code(self):
        cli = self._cli()
        with tempfile.TemporaryDirectory() as folder:
            pdf = pathlib.Path(folder) / "test.pdf"
            pdf.write_bytes(b"%PDF-synthetic-test")
            out = pathlib.Path(folder) / "import.json"
            ledger = pathlib.Path(folder) / "ledger.json"
            answers = iter(("invalid", "1.49", "", "IMPORTIEREN"))
            with patch.object(cli.parser, "parse_kaufland_pdf",
                              return_value=decoded(NO_DISCOUNT)):
                with self.assertRaises(ValueError):
                    cli.process(pdf, out, ledger,
                                input_fn=lambda p: next(answers),
                                print_fn=lambda *args: None)
            self.assertFalse(out.exists())
            self.assertFalse(ledger.exists())


if __name__ == "__main__":
    unittest.main()
