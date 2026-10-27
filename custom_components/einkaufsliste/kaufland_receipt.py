"""Strict offline parser for German Kaufland text-layer eBons.

Not an API client. PDF bytes and purchase details are not retained or logged.
Only validated, manually confirmed EAN/pack prices may reach the existing
Home Assistant receipt_prices archive. Unrecognised layouts fail closed.
"""
from __future__ import annotations

import hashlib
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from .open_prices import valid_ean

MAX_PDF_BYTES = 512_000
MAX_PAGES = 5
MAX_TEXT_CHARS = 35_000
MAX_LINES = 220
MAX_ITEMS = 75
EURO = Decimal("0.01")
_MONEY = r"-?\d{1,5},\d{2}"
_SIMPLE = re.compile(rf"^(?P<name>.+?)\s+(?P<total>{_MONEY})\s+[AB]$")
_INLINE_Q = re.compile(
    rf"^(?P<name>.+?)\s+(?P<qty>\d{{1,3}})\s*\*\s*"
    rf"(?P<unit>{_MONEY})\s+(?P<total>{_MONEY})\s+[AB]$")
_CONT_Q = re.compile(
    rf"^(?P<qty>\d{{1,3}})\s*\*\s*(?P<unit>{_MONEY})"
    rf"\s+(?P<total>{_MONEY})\s+[AB]$")
_WEIGHT = re.compile(
    rf"^(?:(?P<name>.+?)\s+)?(?P<weight>\d{{1,3}},\d{{3}})"
    rf"\s*kg\s+(?P<total>{_MONEY})\s+[AB]$")
_DISCOUNT = re.compile(rf"^(?P<name>.+?)\s+(?P<total>-\d{{1,5}},\d{{2}})$")
_TOTAL = re.compile(rf"^Summe\s+(?P<total>{_MONEY})$")
_SUBTOTAL = re.compile(r"^Zwischensumme\s+\d{1,5},\d{2}$")
_DATE = re.compile(r"Datum:\s*(\d{2})\.(\d{2})\.(\d{2,4})\s+Zeit:\s*\d{2}:\d{2}:\d{2}")
_ID = re.compile(r"Filiale:\s*(\d+)\s+Kasse:\s*(\d+)")
_BON = re.compile(r"Bon:\s*(\d+)")
_EAN = re.compile(r"(?<!\d)(\d{13}|\d{8})(?!\d)")


def _money(value: str) -> Decimal:
    try:
        amount = Decimal(value.replace(",", "."))
        if not amount.is_finite() or amount != amount.quantize(EURO):
            raise ValueError("Ungültiger Eurobetrag")
        return amount
    except (InvalidOperation, ValueError) as err:
        raise ValueError("Ungültiger Eurobetrag") from err


def parse_kaufland_text(text: str, *, today: date | None = None) -> dict:
    """Parse only the item table. Never return address, account or payment text."""
    if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
        raise ValueError("Unzulässiger Bontext")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) > MAX_LINES or not any("kaufland" in line.casefold() for line in lines):
        raise ValueError("Kein unterstützter deutscher Kaufland-Kassenbon")
    found_date = _DATE.search(text)
    found_id = _ID.search(text)
    found_bon = _BON.search(text)
    if not found_date or not found_id or not found_bon:
        raise ValueError("Datum, Filiale, Kasse oder Bonnummer fehlen")
    day, month, year = found_date.groups()
    yr = int(year) if len(year) == 4 else 2000 + int(year)
    try:
        purchased = date(yr, int(month), int(day))
    except ValueError as err:
        raise ValueError("Ungültiges Kaufdatum") from err
    today = today or date.today()
    if not 0 <= (today - purchased).days <= 3650:
        raise ValueError("Bon liegt in der Zukunft oder ist zu alt")
    fingerprint = hashlib.sha256(
        f"kaufland|{found_id.group(1)}|{found_id.group(2)}|"
        f"{purchased.isoformat()}|{found_bon.group(1)}".encode()
    ).hexdigest()

    started = False
    ended = False
    pending = None
    subtotal = False
    rows = []
    discounts = []
    receipt_sum = None
    for line in lines:
        if "Preis EUR" in line:
            started = True
            continue
        if not started or ended:
            continue
        match = _TOTAL.fullmatch(line)
        if match:
            receipt_sum = _money(match["total"])
            ended = True
            continue
        if _SUBTOTAL.fullmatch(line):
            subtotal = True
            pending = None
            continue
        if match := _DISCOUNT.fullmatch(line):
            total = _money(match["total"])
            discounts.append({"amount": str(total), "after_subtotal": subtotal})
            pending = None
            continue
        if match := _INLINE_Q.fullmatch(line):
            name = match["name"]
            quantity = Decimal(match["qty"])
            unit = _money(match["unit"])
            total = _money(match["total"])
            if abs(quantity * unit) != abs(total):
                raise ValueError("Mengenpreis und Positionssumme stimmen nicht überein")
        elif match := _CONT_Q.fullmatch(line):
            if not pending:
                raise ValueError("Mengenzeile ohne Artikel")
            name = pending
            quantity = Decimal(match["qty"])
            unit = _money(match["unit"])
            total = _money(match["total"])
            if abs(quantity * unit) != abs(total):
                raise ValueError("Mengenpreis und Positionssumme stimmen nicht überein")
        elif match := _WEIGHT.fullmatch(line):
            name = match["name"] or pending
            if not name:
                raise ValueError("Gewichtsartikel ohne Namen")
            quantity = Decimal(match["weight"].replace(",", "."))
            unit = None
            total = _money(match["total"])
        elif match := _SIMPLE.fullmatch(line):
            name = match["name"]
            quantity = Decimal("1")
            total = _money(match["total"])
            unit = total
        else:
            if re.search(r"[A-Za-zÄÖÜäöü]", line) and not subtotal:
                pending = line
            continue
        pending = None
        if len(name) > 100 or not name or quantity <= 0:
            raise ValueError("Unplausible Bonposition")
        if len(rows) >= MAX_ITEMS:
            raise ValueError("Zu viele Bonpositionen")
        candidate_codes = [code for code in _EAN.findall(name) if valid_ean(code)]
        # Do not silently infer a GTIN from similar product names.
        code = candidate_codes[0] if len(set(candidate_codes)) == 1 else None
        special = bool(re.search(r"(?i)\b(pfand|leergut|retoure|rückgabe)\b", name))
        rows.append({
            "name": name,
            "quantity": str(quantity),
            "total_eur": str(total),
            "unit_eur": str(unit) if unit is not None else None,
            "product_code": code,
            "eligible": bool(total > 0 and quantity == int(quantity)
                             and unit is not None and not special),
            "reason": ("Rueckgabe/Pfand" if special or total < 0 else
                       "Gewichtspreis/unklare Einheit" if unit is None or
                       quantity != int(quantity) else None),
        })
    if not ended or receipt_sum is None or not rows:
        raise ValueError("Kassenbonsumme oder Artikelbereich fehlt")
    sum_rows = sum((_money(row["total_eur"]) for row in rows), Decimal(0))
    sum_discounts = sum((_money(row["amount"]) for row in discounts), Decimal(0))
    if sum_rows + sum_discounts != receipt_sum:
        raise ValueError("Bonpositionen, Rabatte und Gesamtsumme stimmen nicht überein")
    # Any discount can be basket-level. Never infer discounted per-item paid
    # prices. Require explicit paid-price confirmation for all imported rows.
    return {
        "fingerprint": fingerprint,
        "purchased_on": purchased.isoformat(),
        "sum_eur": str(receipt_sum),
        "discount_eur": str(sum_discounts),
        "manual_price_required": bool(discounts),
        "items": rows,
    }


def extract_pdf_text(data: bytes) -> str:
    """Offline, bounded text extraction; no image OCR and no network."""
    if not isinstance(data, bytes) or not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
        raise ValueError("Ungültige oder zu große PDF-Datei (maximal 500 KiB)")
    from pypdf import PdfReader
    try:
        pdf = PdfReader(io.BytesIO(data), strict=True)
        if pdf.is_encrypted or not 1 <= len(pdf.pages) <= MAX_PAGES:
            raise ValueError("Verschlüsselte oder zu lange PDF-Datei")
        sections = []
        for page in pdf.pages:
            content = page.extract_text() or ""
            sections.append(content)
            if sum(map(len, sections)) > MAX_TEXT_CHARS:
                raise ValueError("Bontext ist zu groß")
        text = "\n".join(sections)
    except ValueError:
        raise
    except Exception as err:
        raise ValueError("PDF konnte nicht sicher gelesen werden") from err
    if not text.strip():
        raise ValueError("Bild-PDF ohne Textschicht; keine unsichere OCR-Schätzung")
    return text


def parse_kaufland_pdf(data: bytes, *, today: date | None = None) -> dict:
    """Parse PDF bytes into a structured result suitable for HA sensor storage.

    Returns keys: fingerprint, date (ISO), store_label, items, sum_eur,
    discount_eur, manual_price_required.
    """
    result = parse_kaufland_text(extract_pdf_text(data), today=today)
    # Normalise field names for the HA service layer
    result.setdefault("date", result.pop("purchased_on", None))
    result.setdefault("store_label", "Kaufland")
    return result


def confirmed_rows(preview: dict, confirmations: list[dict]) -> list[dict]:
    """Build safe historical prices ONLY for explicitly confirmed EAN/paid price."""
    from .receipt_prices import validate_receipt_line
    if not isinstance(confirmations, list) or not 1 <= len(confirmations) <= 50:
        raise ValueError("1 bis 50 ausdrückliche Artikelbestätigungen erforderlich")
    seen = set()
    rows = []
    for item in confirmations:
        if not isinstance(item, dict) or set(item) != {"index", "product_code", "price_eur"}:
            raise ValueError("Ungültige Produktbestätigung")
        index = item["index"]
        if type(index) is not int or index in seen or not 0 <= index < len(preview["items"]):
            raise ValueError("Ungültige oder doppelte Artikelposition")
        seen.add(index)
        original = preview["items"][index]
        if not original["eligible"]:
            raise ValueError("Pfand, Rückgabe oder Mengenware ohne Packungspreis")
        code = item["product_code"]
        if not valid_ean(code):
            raise ValueError("Exakte EAN-8 oder EAN-13 muss bestätigt sein")
        if original["product_code"] and original["product_code"] != code:
            raise ValueError("Abweichende EAN auf Kassenbon")
        paid = _money(str(item["price_eur"]).replace(".", ","))
        qty = Decimal(original["quantity"])
        gross_unit = _money(original["unit_eur"])
        if paid <= 0 or paid > gross_unit:
            raise ValueError("Bezahlter Einzelpreis darf nicht unplausibel sein")
        if not preview["manual_price_required"] and paid != gross_unit:
            raise ValueError("Kein Rabatt vorhanden; Stückpreis muss dem Bon entsprechen")
        rows.append(validate_receipt_line({
            "market": "kaufland",
            "product_code": code,
            "purchased_on": preview["purchased_on"],
            "price_eur": str(paid),
            "discounted": paid != gross_unit,
        }))
    return rows
