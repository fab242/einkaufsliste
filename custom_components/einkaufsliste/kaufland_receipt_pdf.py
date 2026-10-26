"""Local, opt-in German Kaufland PDF receipt parsing; never persists the PDF.

Only typed, reconciled purchase lines are previewed. No OCR, network traffic,
personal/customer fields, automatic GTIN inference or automatic price writes.
"""
import base64
import binascii
import hashlib
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_PDF_BYTES = 1024 * 1024
MAX_PDF_PAGES = 5
MAX_TEXT_CHARS = 50000
MAX_PREVIEW_ROWS = 50

_MONEY = r"-?\d{1,5},\d{2}"
_DATE = re.compile(r"\b(\d{2})\.(\d{2})\.(20\d{2})\b")
_TOTAL = re.compile(r"^(?:summe|gesamtsumme|zu zahlen)\s+(?:€\s*)?(" + _MONEY + r")\s*(?:€)?$", re.I)
_SIMPLE = re.compile(r"^(.{2,100}?)\s+(" + _MONEY + r")\s+[AB]$", re.I)
_QUANTITY = re.compile(r"^(.{2,100}?)\s+(\d{1,3})\s*[*xX]\s*\d{1,5},\d{2}\s+(" + _MONEY + r")\s+[AB]$", re.I)
_CONTINUATION = re.compile(r"^(\d{1,3})\s*[*xX]\s*\d{1,5},\d{2}\s+(" + _MONEY + r")\s+[AB]$", re.I)
_DISCOUNT = re.compile(r"^(.{3,100}?)\s+(-\d{1,5},\d{2})$", re.I)
_SKIP = ("kaufland", "steuer", "mwst", "datum", "beleg", "filiale", "kasse",
         "summe", "zwischensumme", "rabattaktion", "gespart", "karte",
         "payback", "ec-karte", "kartenzahlung", "kontaktlos", "wechselgeld")
_EXCLUDED = ("pfand", "leergut", "retoure", "rückgabe", "rueckgabe", "storno",
             "gutschein", "coupon", "tabak", "zahlung")


def _euro(value):
    return Decimal(value.replace(",", "."))


def _date(lines):
    # Prefer a labelled date, not an arbitrary voucher-expiry date.
    candidates = [line for line in lines if "datum" in line.casefold()]
    candidates += lines
    for line in candidates:
        match = _DATE.search(line)
        if match:
            try:
                result = date(int(match[3]), int(match[2]), int(match[1]))
            except ValueError:
                continue
            if result <= date.today() and (date.today() - result).days <= 3650:
                return result.isoformat()
    raise ValueError("Kein plausibles Kaufdatum im Kaufland-PDF erkannt")


def parse_receipt_text(text):
    """Parse text-layer receipt; reject mismatched totals, never guess prices."""
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_TEXT_CHARS:
        raise ValueError("PDF-Text leer oder zu umfangreich")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    lines = [line for line in lines if line]
    if not any("kaufland" in line.casefold() for line in lines[:18]):
        raise ValueError("Kein deutscher Kaufland-Kassenbon erkannt")
    purchased_on = _date(lines)
    totals = [(i, _euro(m[1])) for i, line in enumerate(lines)
              if (m := _TOTAL.fullmatch(line))]
    if len(totals) != 1:
        raise ValueError("Kassenbon hat keine eindeutige Summe")
    total_at, printed_total = totals[0]
    # A financial discount *after* the declared final total is ambiguous.
    # Do not silently discard it and import potentially incorrect prices.
    for trailing in lines[total_at + 1:]:
        extra = _DISCOUNT.fullmatch(trailing)
        if extra and any(word in extra[1].casefold()
                         for word in ("rabatt", "coupon", "nachlass")):
            raise ValueError("Unerwarteter Rabatt hinter der Bonsumme")
    if printed_total < 0:
        raise ValueError("Ungültige Bonsumme")
    rows = []
    discounts = Decimal("0.00")
    accounted = Decimal("0.00")
    pending = ""
    skipped = 0
    for line in lines[:total_at]:
        lower = line.casefold()
        if (lower.startswith("zwischensumme") or
                lower.startswith("rabattaktion") or
                lower.startswith("gesamt")):
            pending = ""
            continue
        qty_match = _QUANTITY.fullmatch(line)
        plain_match = _SIMPLE.fullmatch(line)
        cont_match = _CONTINUATION.fullmatch(line)
        discount_match = _DISCOUNT.fullmatch(line)
        if qty_match:
            name, quantity, amount = qty_match[1], int(qty_match[2]), _euro(qty_match[3])
        elif cont_match and pending:
            name, quantity, amount = pending, int(cont_match[1]), _euro(cont_match[2])
        elif plain_match:
            name, quantity, amount = plain_match[1], 1, _euro(plain_match[2])
        elif discount_match:
            name, amount = discount_match[1], _euro(discount_match[2])
            # Only unmistakable discount lines count; never turn them into products.
            if not any(word in name.casefold() for word in
                       ("rabatt", "coupon", "ersparnis", "nachlass", "preisvorteil")):
                raise ValueError("Nicht zuordenbarer negativer Bonposten")
            discounts += amount
            pending = ""
            continue
        else:
            if len(line) < 85 and not any(line.casefold().startswith(x) for x in _SKIP):
                pending = line
            continue
        pending = ""
        # Some printed layouts attach a tax class to an XTRA/coupon
        # discount. Never treat such a negative tax-coded discount as a
        # refundable product while silently preserving pre-discount prices.
        if amount < 0 and any(marker in name.casefold()
                              for marker in ("rabatt", "coupon", "nachlass",
                                             "preisvorteil")):
            discounts += amount
            continue
        accounted += amount
        name = " ".join(name.split())[:100]
        excluded = amount <= 0 or quantity < 1 or any(
            marker in name.casefold() for marker in _EXCLUDED)
        price = amount / quantity if quantity else Decimal("0")
        exact_cents = price == price.quantize(Decimal("0.01"))
        if excluded or not exact_cents:
            skipped += 1
            continue
        rows.append({
            "name": name, "quantity": quantity, "price_eur": format(price, ".2f"),
            "line_total_eur": format(amount, ".2f"), "product_code": "",
            "discounted": False,
        })
        if len(rows) > MAX_PREVIEW_ROWS:
            raise ValueError("Mehr als 50 Produktpositionen: Bon aufteilen")
    if not rows:
        raise ValueError("Keine sicher erkennbaren Kaufland-Artikel im PDF")
    if accounted + discounts != printed_total:
        raise ValueError("Bonpositionen und ausgewiesene Gesamtsumme stimmen nicht überein")
    if discounts < 0:
        # No reliable item-level allocation of card/threshold discounts.
        # The purchaser must supply the actual net unit price for each import.
        for row in rows:
            row["price_eur"] = ""
            row["discounted"] = True
    return {
        "purchased_on": purchased_on, "total_eur": format(printed_total, ".2f"),
        "unallocated_discount_eur": format(-discounts, ".2f"),
        "requires_price_review": discounts < 0,
        "skipped_lines": skipped, "products": rows,
    }


def parse_pdf_base64(value):
    """Bounded PDF decode and text extraction in a HA executor thread."""
    if not isinstance(value, str) or len(value) > (MAX_PDF_BYTES * 4 // 3 + 8):
        raise ValueError("PDF ist zu groß (maximal 1 MiB)")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("PDF-Kodierung ungültig") from None
    if len(raw) > MAX_PDF_BYTES or not raw.startswith(b"%PDF-"):
        raise ValueError("Nur gültige PDFs bis 1 MiB erlaubt")
    try:
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(raw), strict=True)
        if pdf.is_encrypted:
            raise ValueError("Verschlüsselte PDFs werden nicht unterstützt")
        if not 1 <= len(pdf.pages) <= MAX_PDF_PAGES:
            raise ValueError("PDF muss 1 bis 5 Seiten enthalten")
        output = []
        size = 0
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            size += len(page_text)
            if size > MAX_TEXT_CHARS:
                raise ValueError("PDF-Text ist zu umfangreich")
            output.append(page_text)
    except ValueError:
        raise
    except Exception:
        raise ValueError("PDF lässt sich nicht sicher lesen") from None
    text = "\n".join(output)
    # Stable across metadata-only PDF re-exports while keeping personal
    # receipt contents out of persistent storage.
    normalized = "\n".join(" ".join(line.split()) for line in text.splitlines())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return digest, parse_receipt_text(text)
