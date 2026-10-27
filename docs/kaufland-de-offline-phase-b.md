# Kaufland Card XTRA: Offline-DE-Belegprüfung (Stand 27.10.2026)

**PR #24 ist nach main gemergt.** Diese Sicherheitsnachbesserungen liegen
nur auf \`feature/kaufland-offline-safety-hardening-20261027\` und benötigen
eine gesonderte Merge-Freigabe. Kein Kaufland-Login, kein API-Abruf, kein
HA-Deployment und keine automatische Bonübertragung.

Die zwei voneinander getrennten Module:
- \`kaufland_de_offline.py\`: rein funktionaler Parser, keinerlei Datei-,
  Netzwerk- oder HA-Zugriffe.
- \`kaufland_de_ledger.py\`: optionaler *lokaler* SQLite-Transaktionsspeicher
  für HMAC-Dublettenkennungen und zuvor vollständig geprüfte Preisbeobachtungen;
  keine Home-Assistant-Integration.

## Synthetisches Eingabeformat (nicht aus realer DE-API bestätigt)

\`parse_synthetic({"transactions": [...]}, secret=..., verified_products=...)\`
akzeptiert begrenzt maximal 20 DE/EUR-Belege (75 Positionen je Bon, Gesamtgröße
256 KiB), Datum \`YYYY-MM-DD\`, eine Bonkennung und nur ganzzahlige Euro-Cent.
Jeder Artikel hat \`name\`, \`quantity\`, \`quantityUnit\`, \`unitPrice\`,
\`total\`, \`gtin\` und optional
\`package={"quantity": 500, "unit": "g"}\`. Für eine vollständige
Bonabstimmung ist \`sum\` (Cent) Pflicht. Optional:
\`refundPositions\` sowie \`discounts=[{"amount": 20}]\` (Bonrabatte),
Positionsrabatte ebenfalls als \`discounts=[{"amount": 20}]\`,
und \`saving\` als nachweislich gleich hoher Gesamtrabatt (Cent).

Der Parser prüft:
1. **Centgenau** \`total = quantity × unitPrice − Positionsrabatte\`.
2. **Bonabgleich** \`sum = Summe(Positionsnetto) − Rückgaben − Bonrabatte\`.
   Die Summe muss exakt aufgehen. Unbekannte Rabatte und Rückgabeformate,
   nicht erklärte \`saving\`-Werte sowie unbekannte Bon- oder Positionsfelder
   führen zu \`reconciled=False\` oder zur Ablehnung. Keine Preisfreigabe.
3. **Identität** durch gültige EAN-Prüfziffer, dieselbe Packungsmenge und
   Einheit im Bon und in einer **zuvor ausdrücklich vertrauenswürdig
   bestätigten** Produktzuordnung:
   \`verified_products={"4066447319637": {"variant_id": "test_500g",
   "pack_quantity": 500, "pack_unit": "g"}}\`.
   Ein bekannter EAN allein genügt nicht. Synthetische EAN im Beispiel ist
   kein Nachweis einer Kaufland-Produkteigenschaft.
4. **Automatische Preisberechtigung** nur bei vollständig abgestimmtem
   rabatt- und rückgabefreiem Bon mit exakt identifizierter Packungsvariante.
   Selbst diese Berechtigung führt zu **keinem automatischen HA-Import**.

Alte synthetische Bon-Eingaben ohne \`sum\` werden zur Vorschau weiterhin
akzeptiert, sind aber niemals für automatische Preisübernahme geeignet.
Belege mit Rabatt oder Rückgabe werden nie automatisch preisberechtigt.
Das Rohformat, Feldnamen und Rabattsemantik der deutschen Card-XTRA-API
sind bisher **nicht belegt**. Jegliche Live-Implementierung benötigt
separat genehmigten, belegten Datenvertrag.

## Durable Offline-Dublettenprüfung

Die getrennte Funktion \`initialize_ledger(connection)\` erzeugt Tabellen in
einer vom Aufrufer **privat angelegten und geschützt gespeicherten** SQLite-DB.
\`commit_verified_receipt(connection, receipt, secret=..., verified_products=...)\`
prüft den synthetischen Bon nochmals vollständig, beginnt eine
\`BEGIN IMMEDIATE\`-Transaktion und schreibt den **HMAC-SHA-256-Bon-Schlüssel**
mit allen historischen Preiszeilen gemeinsam. Wiederholungen liefern
\`False\`; Fehler rollen sämtliche Zeilen und die Bonkennung zurück.
Die DB speichert EAN, lokale Varianten-IDs, Mengen, Preise und Kaufdatum
(private Kaufdaten) **nur lokal** – niemals in GitHub, Logs oder CI-Artefakten.
Bonnummer, Passwort, Zugangstoken und HMAC-Schlüssel werden nicht gespeichert.
Der Aufrufer muss mindestens 32 zufällige Secret-Bytes selbst privat halten
und Datenbankrechte (z. B. 0600), Backup und Löschung selbst absichern.

**Grenze:** Das atomare Ledger garantiert Idempotenz nur für seine **eigenen
SQLite-Preiszeilen**. Eine separate Übernahme in den laufenden
Home-Assistant-Preisspeicher ist dadurch **nicht** transaktionssicher:
Diese Verknüpfung bleibt ausdrücklich unimplementiert und benötigt
eine eigene Freigabe samt serverseitiger Dublettenprüfung.

## Tests (ohne echte Bons)

\`\`\`sh
python -m unittest discover -s tests -p 'test_kaufland_de_offline.py' -v
\`\`\`

Regressionen prüfen Bon- und Positionssummen, Einzel- und Bonrabatte,
Rückgaben, unbekannte Zusatzfelder, fehlerhafte Centwerte, ungültige EAN,
fehlende oder abweichende Packungen, Dubletten nach DB-Neuöffnung sowie
Rollback bei absichtlich fehlgeschlagenem zweiten SQLite-Schreibschritt.

## Noch offen

- DE Card-XTRA-API-Kompatibilität und Zulässigkeit einer automatischen Abfrage
- Autorisierte, sichere Authentifizierung ohne Passwortübergabe an fremde Clients
- Datenvertrag für reale deutsche Boni, Pfand, Leergut, Gewicht und Rabatte
- Serverseitig **atomarer** HA-Import und dauerhafte produktive Idempotenz
- Gesonderte Freigaben für Merge und für jede Home-Assistant-Installation
