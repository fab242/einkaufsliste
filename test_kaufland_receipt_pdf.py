"""Offline, synthetic German Kaufland PDF and receipt text contract tests."""
import base64
import importlib
import io
import unittest
from unittest.mock import patch

from test_ha_price_feed import import_pure_module


def parser():
    import_pure_module()
    return importlib.import_module("custom_components.einkaufsliste.kaufland_receipt_pdf")


SIMPLE = """Kaufland - TESTFILIALE
Datum 26.10.2026
Milch frisch 1,49 A
Bananen 2 * 0,79 1,58 B
Pfandflasche 0,25 B
Summe 3,32
"""

WITH_DISCOUNT = """Kaufland - TESTFILIALE
Datum 26.10.2026
Milch frisch 1,49 A
Bananen 2 * 0,79 1,58 B
Pfandflasche 0,25 B
K Card XTRA Rabatt -0,20
Summe 3,12
"""


def synthetic_pdf(text):
    """Use a tiny, fully in-memory, synthetic PDF; no real shopping data."""
    from pypdf import PdfWriter
    from pypdf.generic import (
        DictionaryObject, NameObject, DecodedStreamObject,
    )
    w = PdfWriter()
    p = w.add_blank_page(width=595, height=842)
    # Standard 14 Helvetica avoids bundled fonts or external resources.
    resources = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
        })
    })
    p[NameObject("/Resources")] = resources
    lines = ["BT /F1 12 Tf 30 790 Td"]
    for i, line in enumerate(text.splitlines()):
        line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        lines.append(("0 -15 Td " if i else "") + "(" + line + ") Tj")
    lines.append("ET")
    stream = DecodedStreamObject()
    stream.set_data("\n".join(lines).encode("latin-1"))
    p[NameObject("/Contents")] = w._add_object(stream)
    out = io.BytesIO()
    w.write(out)
    return base64.b64encode(out.getvalue()).decode("ascii")


class KauflandReceiptPdfTests(unittest.TestCase):
    def test_valid_simple_pdf_and_exact_total(self):
        m = parser()
        digest, result = m.parse_pdf_base64(synthetic_pdf(SIMPLE))
        self.assertEqual(len(digest), 64)
        self.assertEqual(result["purchased_on"], "2026-10-26")
        self.assertEqual(result["total_eur"], "3.32")
        self.assertEqual(result["skipped_lines"], 1)
        self.assertFalse(result["requires_price_review"])
        self.assertEqual(len(result["products"]), 2)
        self.assertEqual(result["products"][0]["name"], "Milch frisch")
        self.assertEqual(result["products"][0]["price_eur"], "1.49")
        self.assertEqual(result["products"][1]["quantity"], 2)
        self.assertEqual(result["products"][1]["price_eur"], "0.79")
        self.assertEqual(result["products"][1]["product_code"], "")

    def test_discounts_require_manual_net_price(self):
        result = parser().parse_receipt_text(WITH_DISCOUNT)
        self.assertEqual(result["unallocated_discount_eur"], "0.20")
        self.assertTrue(result["requires_price_review"])
        self.assertEqual(result["products"][0]["price_eur"], "")
        self.assertTrue(all(x["discounted"] for x in result["products"]))

    def test_tax_coded_xtra_discount_requires_manual_net_price(self):
        # Real-looking Kaufland formats may give discounts a tax suffix.
        altered = WITH_DISCOUNT.replace(
            "K Card XTRA Rabatt -0,20", "K Card XTRA Rabatt -0,20 A")
        result = parser().parse_receipt_text(altered)
        self.assertEqual(result["unallocated_discount_eur"], "0.20")
        self.assertTrue(result["requires_price_review"])
        self.assertTrue(all(x["price_eur"] == "" for x in result["products"]))

    def test_refund_is_counted_but_not_importable(self):
        result = parser().parse_receipt_text(SIMPLE.replace(
            "Pfandflasche 0,25 B", "Leergut -0,25 B").replace("3,32", "2,82"))
        self.assertEqual(result["skipped_lines"], 1)
        self.assertEqual(len(result["products"]), 2)

    def test_wrong_total_unrecognized_layout_and_adversarial_content(self):
        m = parser()
        for wrong in (
            SIMPLE.replace("Summe 3,32", "Summe 3,31"),
            SIMPLE.replace("Kaufland", "Unbekannter Laden"),
            SIMPLE.replace("Summe 3,32", "Summe 3,32\nSumme 3,32"),
            SIMPLE.replace("Datum 26.10.2026", "Datum 32.10.2026"),
            SIMPLE.replace("Summe 3,32", "Summe 3,32\nRabatt -0,20"),
        ):
            with self.subTest(wrong=wrong[:40]), self.assertRaises(ValueError):
                m.parse_receipt_text(wrong)

    def test_reject_non_pdf_invalid_base64_and_large_input(self):
        m = parser()
        for invalid in ("abc", base64.b64encode(b"NO PDF").decode(), "a" * 1400001):
            with self.subTest(invalid=invalid[:20]), self.assertRaises(ValueError):
                m.parse_pdf_base64(invalid)

    def test_legacy_image_only_pdf_rejected(self):
        from pypdf import PdfWriter
        m = parser()
        w = PdfWriter()
        w.add_blank_page(width=595, height=842)
        buf = io.BytesIO()
        w.write(buf)
        with self.assertRaises(ValueError):
            m.parse_pdf_base64(base64.b64encode(buf.getvalue()).decode())

    def test_oversized_text_and_invalid_date_fail_closed(self):
        m = parser()
        with self.assertRaises(ValueError):
            m.parse_receipt_text(SIMPLE + "a" * 50001)
        with self.assertRaises(ValueError):
            m.parse_receipt_text(SIMPLE.replace("26.10.2026", "26.10.2040"))


if __name__ == "__main__":
    unittest.main()
