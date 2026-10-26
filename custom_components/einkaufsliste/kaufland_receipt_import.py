"""Ephemeral, user-confirmed Kaufland PDF preview and atomic receipt preparation.

The complete PDF, printed shopper details and raw texts are never persisted.
Only confirmed historical EAN/package prices and a content hash are stored.
"""
import json
import re
import secrets
from decimal import Decimal
from time import monotonic

from .receipt_prices import validate_receipt_line

PREVIEW_TTL_SECONDS = 600
MAX_IMPORTED_DIGESTS = 3000
MAX_CONFIRM_CHARS = 15000


class ReceiptImportSession:
    def __init__(self):
        self._pending = None

    def preview(self, digest, parsed, existing_hashes):
        if not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None:
            raise ValueError("Ungültige PDF-Prüfsumme")
        if digest in existing_hashes:
            raise ValueError("Dieser Kaufland-Bon wurde bereits importiert")
        if not isinstance(parsed, dict) or not isinstance(parsed.get("products"), list):
            raise ValueError("Ungültige Bonvorschau")
        if not 1 <= len(parsed["products"]) <= 50:
            raise ValueError("Bon benötigt 1 bis 50 Produktpositionen")
        token = secrets.token_urlsafe(32)
        self._pending = {"token": token, "expires": monotonic() + PREVIEW_TTL_SECONDS,
                         "sha256": digest, "preview": parsed}
        # Avoid sending the digest and original PDF text to the browser.
        return {**parsed, "token": token}

    def prepare_confirmation(self, token, selections_json, store):
        pending = self._pending
        if (pending is None or not isinstance(token, str) or
                not secrets.compare_digest(token, pending["token"]) or
                monotonic() > pending["expires"]):
            raise ValueError("Bonvorschau abgelaufen; PDF bitte erneut auswählen")
        sha = pending["sha256"]
        hashes = store.get("kaufland_receipt_hashes", [])
        if (not isinstance(hashes, list) or len(hashes) >= MAX_IMPORTED_DIGESTS or
                sha in hashes):
            raise ValueError("Bon bereits vorhanden oder Importgrenze erreicht")
        if not isinstance(selections_json, str) or len(selections_json) > MAX_CONFIRM_CHARS:
            raise ValueError("Importauswahl ungültig oder zu groß")
        try:
            choices = json.loads(selections_json)
        except (TypeError, ValueError):
            raise ValueError("Ungültige Auswahl") from None
        if not isinstance(choices, list) or not 1 <= len(choices) <= 50:
            raise ValueError("Mindestens eine bestätigte Produktposition erforderlich")
        preview = pending["preview"]
        rows = preview["products"]
        selected_indexes = set()
        prepared = []
        for choice in choices:
            if (not isinstance(choice, dict) or
                    set(choice) != {"index", "product_code", "price_eur"}):
                raise ValueError("Importauswahl enthält unbekannte Felder")
            i = choice["index"]
            if type(i) is not int or not 0 <= i < len(rows) or i in selected_indexes:
                raise ValueError("Ungültige oder doppelte Artikelposition")
            selected_indexes.add(i)
            product = rows[i]
            submitted = choice["price_eur"]
            if not isinstance(submitted, str):
                raise ValueError("Bonpreis muss bestätigt werden")
            try:
                price = Decimal(submitted.replace(",", "."))
            except Exception:
                raise ValueError("Bonpreis ungültig") from None
            if (not price.is_finite() or price <= 0 or
                    price != price.quantize(Decimal("0.01"))):
                raise ValueError("Preis je Packung muss positiv und centgenau sein")
            if preview["requires_price_review"]:
                original = Decimal(product["line_total_eur"]) / int(product["quantity"])
                if price > original:
                    raise ValueError("Bestätigter Preis liegt über dem Bonartikelpreis")
            elif price != Decimal(product["price_eur"]):
                raise ValueError("Unveränderter Bonpreis stimmt nicht mit PDF überein")
            prepared.append(validate_receipt_line({
                "product_code": choice["product_code"], "market": "kaufland",
                "price_eur": format(price, ".2f"),
                "purchased_on": preview["purchased_on"],
                "discounted": bool(preview["requires_price_review"]),
                "store_label": "",
            }))
        return sha, prepared

    def clear(self):
        self._pending = None
