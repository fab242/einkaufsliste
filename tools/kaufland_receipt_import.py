"""Offline Kaufland PDF -> reviewed Home Assistant receipt_prices JSON.

Run on a trusted local computer, not in an online notebook. The PDF, names,
account/receipt identifiers and payment data never appear in the export.
This tool NEVER contacts Kaufland or Home Assistant.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Load only the pure helper modules without importing Home Assistant itself.
# Production tooling must not depend on a test helper or HA installation.
for name, location in (
    ("custom_components", ROOT / "custom_components"),
    ("custom_components.einkaufsliste", ROOT / "custom_components" / "einkaufsliste"),
):
    if name not in sys.modules:
        package = types.ModuleType(name)
        package.__path__ = [str(location)]
        sys.modules[name] = package
parser = importlib.import_module("custom_components.einkaufsliste.kaufland_receipt")


def _secure_json_write(path: pathlib.Path, data) -> None:
    """Create private JSON without overwriting existing files."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def process(pdf_path: pathlib.Path, out: pathlib.Path, ledger: pathlib.Path,
            *, input_fn=input, print_fn=print) -> bool:
    if not pdf_path.is_file() or pdf_path.stat().st_size > parser.MAX_PDF_BYTES:
        raise ValueError("Nur einzelne lokale Kaufland-PDFs bis 500 KiB")
    preview = parser.parse_kaufland_pdf(pdf_path.read_bytes())
    done = []
    if ledger.exists():
        if ledger.stat().st_size > 25_000:
            raise ValueError("Dubletten-Liste zu groß")
        done = json.loads(ledger.read_text(encoding="utf-8"))
        if not isinstance(done, list) or len(done) > 1000 or any(
                not isinstance(x, str) or len(x) != 64 for x in done):
            raise ValueError("Dubletten-Liste beschädigt")
    if preview["fingerprint"] in done:
        raise ValueError("Dieser Kaufland-Bon wurde bereits exportiert")
    print_fn("Kaufland-Bon: Datum", preview["purchased_on"],
             "Summe", preview["sum_eur"], "EUR")
    print_fn("Rabatte separat:", preview["discount_eur"],
             "EUR. Positionen:", len(preview["items"]))
    print_fn("PDF enthält keine verlässlich bestätigten EANs? Dann EAN selbst "
             "am Produkt überprüfen. Niemals aus dem Namen raten.")
    if preview["manual_price_required"]:
        print_fn("Achtung: Bon mit Rabatten; final bezahlten Einzelpreis "
                 "pro ausgewähltem Artikel selbst kontrollieren.")
    confirmations = []
    for i, row in enumerate(preview["items"]):
        print_fn(f"{i+1}. {row['name']} | Menge {row['quantity']}"
                 f" | Zeilenbetrag {row['total_eur']} EUR"
                 f" | importierbar: {row['eligible']}")
        if not row["eligible"]:
            continue
        ean = input_fn(f"  Bestätigte EAN für Position {i+1} "
                       "(leer = überspringen): ").strip()
        if not ean:
            continue
        if row["product_code"] and ean != row["product_code"]:
            raise ValueError("Eingabe widerspricht der EAN des Bons")
        raw_price = input_fn("  Tatsächlich bezahlter Stückpreis in EUR "
                             "(z. B. 1.49): ").strip()
        confirmations.append({
            "index": i, "product_code": ean, "price_eur": raw_price,
        })
    if not confirmations:
        print_fn("Keine Artikel bestätigt; keine Ausgabe geschrieben.")
        return False
    rows = parser.confirmed_rows(preview, confirmations)
    print_fn(f"Vorschau: {len(rows)} bestätigte EAN-/Preiszeilen für "
             "das lokale Home-Assistant-Bonpreisarchiv:")
    for row in rows:
        print_fn(f"  EAN {row['product_code']} | "
                 f"{row['price_eur']} EUR | {row['purchased_on']}"
                 + (" | rabattiert" if row["discounted"] else ""))
    approval = input_fn("Zum Erzeugen der Importdatei genau "
                         "'IMPORTIEREN' eingeben: ").strip()
    if approval != "IMPORTIEREN":
        print_fn("Abgebrochen; keine Datei gespeichert.")
        return False
    # No overwrite. Sensitive raw content, names and bon IDs are omitted.
    if out.exists():
        raise ValueError("Zieldatei existiert bereits; kein Überschreiben")
    if ledger.exists() and ledger.is_symlink():
        raise ValueError("Unsichere Dubletten-Listenverknüpfung")
    _secure_json_write(out, rows)
    try:
        # Only hashes, never raw receipt IDs or purchase data.
        if ledger.exists():
            previous = ledger.read_text(encoding="utf-8")
            if json.loads(previous) != done:
                raise ValueError("Dubletten-Liste wurde parallel verändert")
            temp = ledger.with_suffix(".tmp")
            if temp.exists():
                raise ValueError("Temporäre Dubletten-Liste existiert bereits")
            _secure_json_write(temp, [*done, preview["fingerprint"]])
            os.replace(temp, ledger)
        else:
            _secure_json_write(ledger, [preview["fingerprint"]])
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    print_fn("Importdatei lokal erstellt. Übernahme in Home Assistant "
             "erfordert einen eigenen bewussten Aufruf von "
             "einkaufsliste.import_receipt_prices.")
    return True


def main() -> int:
    cli = argparse.ArgumentParser(description="Kaufland PDF lokal sicher auswerten")
    cli.add_argument("pdf", type=pathlib.Path, help="Lokal heruntergeladener Text-PDF-Bon")
    cli.add_argument("--out", type=pathlib.Path, required=True,
                     help="Neues, nicht vorhandenes HA-Import-JSON")
    cli.add_argument("--ledger", type=pathlib.Path,
                     default=pathlib.Path.home() / ".local" / "share" /
                             "einkaufsliste" / "bon-fingerprints.json")
    args = cli.parse_args()
    try:
        process(args.pdf, args.out, args.ledger)
    except (OSError, ValueError, RuntimeError) as err:
        print(f"Kein Import: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
