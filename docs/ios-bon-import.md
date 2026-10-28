# iOS Bon-Import – Kaufland PDF an Home Assistant

## Empfohlen: Upload-Knopf in der Einkauf-Flex-Karte (nur iPhone, ab Karte 1.13.0; Scan/Merken ab 1.14.0)

Kein Kurzbefehl, kein Token, keine URL. Die Karte nutzt die normale Anmeldung der Home-Assistant-App und denselben einzigen PDF-Eingang `einkaufsliste.import_receipt_pdf`.

1. Kaufland-Bon-PDF einmal ablegen: in Kaufland-App/Mail **Teilen → In Dateien sichern** (z. B. iCloud Drive).
2. In der Home-Assistant-App auf dem iPhone in der Einkauf-Flex-Karte oben auf das **Upload-Symbol** tippen.
3. **PDF auswählen** → Datei aus Dateien/iCloud Drive wählen. Die erkannten Positionen erscheinen im Dialog.
4. Je Artikel die EAN eintragen – ohne Abtippen: **Scan-Knopf** neben dem Feld öffnet den Barcode-Scanner der HA-App (ab Karte 1.14.0). Einmal bestätigte Zuordnungen „Bon-Text → EAN“ werden gemerkt und beim nächsten Bon mit exakt gleichem Text vorausgefüllt („EAN gemerkt“), müssen aber weiterhin mit „Geprüfte übernehmen“ bestätigt werden. Leere Zeilen werden übersprungen; Pfand, Rückgaben und Gewichtsware sind nicht übernehmbar.
5. Bei Bonrabatten den tatsächlich bezahlten Einzelpreis selbst eintragen; ohne Rabatt ist der Bonpreis fest.
6. **Geprüfte übernehmen** ruft `confirm_receipt_pending` auf und schließt den Bon ab. **Bon verwerfen** entfernt nur die Vorschau.

Der Knopf erscheint ausschließlich bei iPhone-Geräten (User-Agent `iPhone`/`iPod`), nicht auf iPad, Android oder Desktop. Ein Zähler am Knopf zeigt noch nicht geprüfte Bons. Grenzen: Text-PDF, max. 500 KB; Scans/Fotos werden abgelehnt. Die ausstehende Vorschau lebt nur im Arbeitsspeicher und verschwindet bei einem HA-Neustart.

---

## Alternative: eigener Kurzbefehl über die REST-API

**Hinweis:** iOS importiert seit iOS 15 nur von Apple signierte Kurzbefehle (iCloud-Link oder Signatur am Mac). Eine generierte `.shortcut`-Datei lässt sich nicht importieren; der Kurzbefehl muss von Hand angelegt werden. Für die meisten ist der Karten-Upload oben einfacher.

Dieser Workflow schickt einen Kaufland-Kassenbon aus einer iOS-App (Kaufland-App, Mail, Dateien, Safari) per Teilen-Menü an Home Assistant – via Tailscale ohne öffentliche Erreichbarkeit.

---

## Voraussetzungen

| Bedingung | Details |
|---|---|
| Tailscale | Auf iPhone **und** HA-Host aktiv; Tailscale-IP des HA bekannt |
| HA-Zugriffstoken | Nur für privaten HA-Zugriff; Token wie ein Passwort behandeln, nicht in Git, Screenshots, Logs oder geteilten Kurzbefehlen speichern. Wenn möglich kürzer gültige, widerrufbare Anmeldemethode bevorzugen. |
| HA-entry_id | `<DEINE_ENTRY_ID>` (aus `sensor.einkaufsliste_preisübersicht` → entry_id) |
| iOS-Kurzbefehle | App vorinstalliert (ab iOS 13) |
| PDF | Textbasierter Kaufland-Bon (kein Foto/Scan), max 512 KiB |

---

## Schritt 1 – Kurzbefehl anlegen

1. **Kurzbefehle-App** öffnen → **+** (neuer Kurzbefehl)
2. Name: **„Kaufland Bon importieren"**
3. Aktionen in dieser Reihenfolge hinzufügen:

### Aktion 1 – Eingabe aus Teilen-Menü empfangen
- **„Kurzbefehl-Eingabe"** → Eingabetyp: **Dateien** (PDF)
- „Im Teilen-Blatt anzeigen" aktivieren

### Aktion 2 – PDF-Daten holen
- **„Inhalt der URL"** → Eingabe: `Kurzbefehl-Eingabe`
- Ergebnis speichern in Variable: `pdf_daten`

### Aktion 3 – Base64 kodieren
- **„Base64 kodieren"** → Eingabe: Variable `pdf_daten`
- Kodierung: **Base64-kodieren**
- Ergebnis speichern in Variable: `pdf_base64`

### Aktion 4 – JSON-Body zusammenbauen
- **„Text"**-Aktion mit folgendem Inhalt (Variablen per Magic Variable einfügen):
```
{"entry_id":"<DEINE_ENTRY_ID>","pdf_base64":"[pdf_base64]"}
```
- Ergebnis speichern in Variable: `body`

### Aktion 5 – HTTP-Request an HA senden
- **„Inhalt der URL"**:
  - URL: `http://<TAILSCALE-IP>:8123/api/services/einkaufsliste/import_receipt_pdf`
  - Methode: **POST**
  - Header hinzufügen:
    - `Authorization`: `Bearer <DEIN_HA_TOKEN>`
    - `Content-Type`: `application/json`
  - Anfrage-Text: Variable `body`
- Ergebnis speichern in Variable: `antwort`

### Aktion 6 – Ergebnis anzeigen
- **„Ergebnis anzeigen"** → Eingabe: Variable `antwort`

---

## Schritt 2 – Kurzbefehl testen

1. Kassenbon-PDF auf dem iPhone öffnen (z. B. in Mail oder Dateien)
2. Teilen-Menü → **„Kaufland Bon importieren"**
3. Kurzbefehl läuft durch; Antwort zeigt:
   ```json
   {"item_count": 12, "bon_date": "2026-10-25", ...}
   ```
4. In HA: `sensor.einkaufsliste_receipt_pending` zeigt jetzt **12 Positionen**

---

## Schritt 3 – Positionen in HA bestätigen

Der Sensor `sensor.einkaufsliste_receipt_pending` enthält alle erkannten Positionen mit:
- `name` – Artikelbezeichnung vom Bon
- `total_eur` – Gesamtbetrag der Position
- `product_code` – EAN, falls direkt auf dem Bon erkannt (kann `null` sein)
- `eligible` – `true` wenn keine Pfand-/Gewichtsposition

### Für jede gewünschte Position:
1. EAN am Artikel scannen / prüfen
2. Service `einkaufsliste.import_receipt_prices` aufrufen mit bestätigter EAN + Preis
3. Nach allen Bestätigungen: Service `einkaufsliste.clear_receipt_pending` mit `fingerprint` aufrufen

---

## Sicherheitshinweise

- **Tailscale-only**: Der Webhook ist nicht öffentlich erreichbar – nur im Tailscale-Netz
- **PDF wird nicht gespeichert**: Nur Textinhalt wird geparst, keine Bilddaten
- **Kein Auto-Import**: Alle Preise müssen manuell mit EAN bestätigt werden
- **Token sichern**: HA-Langzeittoken nicht in der Notizen-App speichern; Keychain des iPhones nutzen
- **Keine Bondaten in GitHub**: Weder PDF noch Boninhalt ins Repository kopieren

---

## Troubleshooting

| Problem | Lösung |
|---|---|
| `"Bon konnte nicht gelesen werden"` | PDF ist ein Scan/Foto (Bild-PDF) – nur Text-PDFs werden unterstützt |
| `"PDF zu groß"` | Bon hat mehr als 512 KiB – kommt bei normalen Kaufland-Bons nicht vor |
| `403 Forbidden` | HA-Token abgelaufen oder falsch eingegeben |
| Keine Antwort / Timeout | Tailscale auf iPhone und HA-Host aktiv? HA läuft? |
| `item_count: 0` | Bon-Layout nicht erkannt – Layout an fab242/einkaufsliste melden (anonymisiert) |
| Doppelter Bon | Gleicher Bon wird automatisch abgewiesen (Fingerprint-Schutz) |


## Bestätigter Preisimport nach dem iOS-Teilen (Feature-Branch)

Der bisherige iOS-Import über `import_receipt_pdf` und den Pending-Sensor bleibt
unverändert. **Er speichert noch keine Preiszeilen.** Nur nach der bewussten
Prüfung aller ausgewählten Produkt-EANs und bezahlten Stückpreise darf der
neue HA-Dienst `einkaufsliste.confirm_receipt_pending` aufgerufen werden.

Im Home-Assistant-Entwicklerwerkzeug Aktionen wird dafür der Fingerprint aus
dem Pending-Sensor zusammen mit `entry_id` und einem JSON-Array ausdrücklich
bestätigter Produkte verwendet:

```yaml
action: einkaufsliste.confirm_receipt_pending
data:
  entry_id: "<DEINE_ENTRY_ID>"
  fingerprint: "<BON_FINGERPRINT>"
  selections_json: '[{"index":0,"product_code":"4066447319637","price_eur":"1.25"}]'
```

Beispielwerte sind **synthetisch**, nicht aus persönlichen Bons. Der `index`
bezieht sich auf die ausgewählte Position der Vorschau, `product_code`
muss am Produkt geprüft und `price_eur` der tatsächliche Einzelpackungspreis
sein. Ungenaue Gewichtsartikel, Pfand, Retouren und ungültige EANs werden
verworfen. Bei Bonrabatten keine Stückpreise automatisch schätzen: den
wirklich bezahlten Betrag gesondert prüfen. Vollständige Vorabprüfung,
gemeinsamer privater atomarer Speicher von Preiszeilen und Fingerprint
und dauerhafte Dublettenabwehr gelten nur für erfolgreich bestätigte Importe.
Nach Erfolg wird die betreffende ausstehende Sensor-Vorschau gelöscht.

**Sicherheit:** Keine echten Tokens, IPs, Konfigurationskennungen, echten
Bons, kompletten HTTP-Antworten oder Einkaufsdaten in GitHub kopieren.
Ein langlebiges Bearer-Token ist besonders schutzbedürftig.
`http://` nur durch einen eigenen, ausdrücklich sicheren lokalen
Verbindungspfad verwenden; vorzugsweise HTTPS mit gültigem Zertifikat
über Tailscale. Ein geteiltes iOS-Kurzbefehl-Exportpaket darf niemals
Zugangstoken enthalten. Für realen HA-Einsatz ist eine separate
Installationsfreigabe erforderlich; der neue Dienst existiert bis dahin
nur im Feature-Branch.
