# Einkaufsliste – Produktpreise direkt in Home Assistant

## Archiv gedruckter Einkaufslisten – 0.12.0 / Flex-Karte 1.18.0 (Feature-Branch)

**Status:** Nur Feature-Branch/PR; nicht nach `main` gemergt, nicht in Home Assistant installiert.

- **Drucken verschiebt ins Archiv:** „Drucken“ in der Flex-Karte druckt wie bisher. Erst nach erfolgreichem Druck werden genau die gedruckten offenen Artikel (Name + Menge) als neue Liste mit Datum archiviert, erst danach von der Einkaufsliste entfernt. Schlägt Drucken oder Archivieren fehl, bleibt die Liste unverändert.
- **Archiv in der Karte:** einklappbarer Bereich „Archiv (n)“ unter „Erledigt“; jede Liste mit Datum (bei mehreren am selben Tag mit Uhrzeit), aufklappbar mit Mengen. Knopf **„Wieder auf die Liste“** setzt alle Artikel einer Liste samt Menge zurück auf die Einkaufsliste (vorhandene offene Einträge werden nicht doppelt angelegt); das Archiv bleibt dabei erhalten.
- **Höchstens 10 Listen:** Bei der elften wird die älteste gelöscht.
- Speicherung im privaten Store der Integration (Schlüssel `archive`), gleich auf allen Geräten. Neue Dienste: `list_archive` (nur lesend), `archive_list` (validiert, atomar). `reset_price_data` lässt das Archiv unberührt.
- Bon-Zuordnung „Was hast du gekauft?“ schlägt zusätzlich die Artikel der zuletzt gedruckten Liste vor, weil die Einkaufsliste nach dem Druck leer ist.
- Grenzen: Archiviert wird nur über den Druckknopf der Karte, nicht beim direkten Start des Skripts `script.einkaufszettel_drucken`. Der Schalter „Nach Druck abhaken“ ist damit praktisch wirkungslos. Mit älterer Integration druckt die Karte wie bisher, ohne Archiv.

## Favoriten-Kategorien anpassen – 0.11.0 / Flex-Karte 1.17.1

**Status:** In `main` gemergt (PR #43, Karte 1.17.1 mit PR #45) und am 12.11.2026 in Home Assistant installiert (siehe STATUS.md).

Im **Bearbeiten-Modus** der Favoriten lassen sich die Kategorien ändern: Kategorie antippen (öffnet nur ihre Favoriten) → **„Kategorie bearbeiten“** (Stift-Knopf, nur im Bearbeiten-Modus, ab Karte 1.17.1) → Name, Symbol (`mdi:…`, mit Vorschlägen) ändern, nach oben/unten verschieben oder löschen; Kachel „+ Kategorie“ legt neue an. „Sonstiges“ ist reserviert, steht immer zuletzt und kann nicht umbenannt oder gelöscht werden.

- Speicherung im privaten Store der Integration (Schlüssel `categories`), damit alle Geräte dieselben Kategorien sehen. Ohne gespeicherte Kategorien gelten die 8 Standardkategorien bzw. die der Karten-Konfiguration; es gibt keine Migration.
- Umbenennen: Favoriten wandern mit; der alte Name bleibt als Alias gespeichert, solange ihn ein Favorit nutzt – so geht kein Favorit verloren, selbst wenn ein Todo-Eintrag nicht umgestellt werden konnte.
- Löschen (mit Rückfrage): Favoriten dieser Kategorie wechseln zu „Sonstiges“.
- Grenzen: höchstens 30 Kategorien, Name höchstens 40 Zeichen, eindeutig ohne Beachtung der Groß-/Kleinschreibung, Symbol `mdi:…`.
- Neue Dienste: `list_categories` (nur lesend), `save_categories` (atomar, validiert). `reset_price_data` lässt Kategorien unberührt. Mit älterer Integration blendet die Karte die Bearbeitung aus und zeigt einen Hinweis.
- Hinweis: Eine Installation von 0.11.0 enthält alle Änderungen seit dem zuletzt installierten Stand (siehe STATUS.md).

## Einfacher Bon-Ablauf „Was hast du gekauft?“ – 0.10.0 / Flex-Karte 1.16.0 (Feature-Branch)

**Status:** In `main` gemergt (PR #40) und in Home Assistant installiert (siehe STATUS.md, 2026-10-28).

1. **🧾 Kassenbon** → Kaufland-PDF wählen.
2. Die Karte zeigt **deine Einträge** (offen und erledigt) plus gefundene Favoriten, jeweils mit vorgeschlagener Bon-Zeile und Preis. Grundlage: gemerkte Zuordnung → bekannte EAN → Textähnlichkeit (Abkürzungen wie „MINERALW.“, Komposita wie „H-MILCH“). Jede Zeile ist änderbar oder „nicht gekauft“.
3. EAN optional: automatisch gemerkt/vom Eintrag, Einzel-Scan 📷 oder **„Alles nacheinander scannen“** (HA-App-Scanner bleibt offen, jeder Scan wird zugeordnet; unbekannte EANs nur dann bei Open Food Facts nachgeschlagen).
4. **Preise speichern** → Preis steht am Eintrag („Eigener Bonpreis vom …“). Zuordnungen werden für den nächsten Bon gemerkt.

Neue Dienste: `receipt_suggestions`, `receipt_match_scan` (nur lesend), `save_receipt_items` (atomar, Bon-Dublette gesperrt). Preise je Eintragsname in `item_receipt_prices` (max. 20 je Eintrag); mit EAN zusätzlich im EAN-Bonarchiv für den Marktvergleich. Eine manuell gewählte andere Produktauswahl wird nicht überschrieben. Rabatt-Bons: Preis vorausgefüllt, editierbar, höchstens Bonpreis. `reset_price_data` löscht auch `item_receipt_prices`. Bonpreise sind historisch, keine aktuellen Regalpreise.

## iPhone-Bon-Upload in der Flex-Karte (27.10.2026)

**Per PR #31 nach `main` gemergt.** Einkauf-Flex-Karte **1.13.0**; Backend **0.7.3** deklariert `pypdf` als Manifest-Abhängigkeit, damit Home Assistant den PDF-Leser installiert (vorher fehlte die Angabe). Installation in Home Assistant erfolgt separat und wird in `STATUS.md` dokumentiert.

Die Einkauf-Flex-Karte zeigt **ausschließlich auf dem iPhone** einen Upload-Knopf: PDF aus Dateien/iCloud Drive wählen, erkannte Positionen im Dialog prüfen, EAN je Artikel eintragen, dann „Geprüfte übernehmen“ (`confirm_receipt_pending`) oder „Bon verwerfen“ (`clear_receipt_pending`). Die Karte ist nur ein weiterer Client des einzigen PDF-Eingangs `import_receipt_pdf`; kein Token, keine URL und kein Kurzbefehl nötig. Keine automatische EAN-Zuordnung per Produktname. Anleitung: [docs/ios-bon-import.md](docs/ios-bon-import.md).

## Kaufland-Bonimport vereinheitlicht (27.10.2026)

**Per PR #30 nach `main` gemergt, nicht in Home Assistant installiert.** Versionen auf `main`: Backend **0.7.2**, Einkauf-Flex-Karte **1.12.1**.

Der in PR #27 gemergte **iOS-Teilen-Import** bleibt der einzige PDF-Eingang (`import_receipt_pdf` → Pending-Sensor). Neu: `confirm_receipt_pending` übernimmt nur bewusst bestätigte EANs und tatsächlich gezahlte Einzelpackungspreise; Preiszeilen und SHA-256-Bon-Fingerprint werden in **einem einzigen privaten, atomaren HA-Store-Snapshot** gespeichert. Unbestätigte, unklare oder bereits importierte Positionen werden nicht übernommen. Kein zweiter PDF-Upload, keine automatische Freigabe.

Außerdem enthält der Branch die im noch offenen PR #29 entwickelten, einmaligen **EAN-/Packungsbestätigungen samt Widerruf** im bestehenden Einkaufsdialog. Vorhandene Favoriten, Produktwahlen, manuelle Preise, alte PDF- und Sensorfunktionen bleiben erhalten. Das automatische Kaufland-Card-XTRA-Abholen bleibt gesperrt; keine echte API oder HA-Verbindung wurde benutzt.

Die [iOS-Anleitung](docs/ios-bon-import.md) verwendet keine echte HA-`entry_id` mehr und erklärt Tokensicherheit und die manuelle Bestätigung. Der alte PR #22 wird **nicht** vollständig übernommen; seine zusätzliche PDF-Uploadebene wäre redundant. Der frühere PR #29 bleibt unverändert und wird nicht automatisch gemergt. Beide bestehenden PRs benötigen gesonderte Review-/Statusentscheidungen.

---


## Kaufland-DE: idempotenter Offline-Import in den HA-Speicher (Feature-Branch, 2026-10-27)

**Nur in `feature/kaufland-ha-idempotent-offline-import-20261027` als PR, nicht nach `main` gemergt und nicht in HA installiert.** Der interne Importbaustein `kaufland_ha_import.py` speichert geprüfte historische Bonpreise und HMAC-Dublettenkennungen gemeinsam in **einem privaten, atomar schreibenden Home-Assistant-Store**. Bereits gespeicherte Favoriten, Produktauswahlen und manuelle Bonpreise werden nicht verändert. Parallele PreferenceStore-Schreiber werden gesperrt; Fehler vor erfolgreichem Speichern verändern den aktiven Zustand nicht.

**Standardmäßig inaktiv:** kein neuer HA-Service, kein GUI-Import, keine Kaufland-API-Abfrage, kein Login und keine automatische Synchronisation. Nur zuvor unabhängig verifizierte EAN-/Packungszuordnungen sind zulässig. Deutsche API-Kompatibilität und Nutzungserlaubnis weiterhin offen. Details und Offline-Tests: [Kaufland HA Offline-Import](docs/kaufland-ha-offline-import.md).

---


## Kaufland-DE: Offline-Sicherheitsnachbesserung (PR in Prüfung, 2026-10-27)

**Basismodul:** Offline-DE-Parser und HMAC-Dublettenkennung aus PR #24 sind bereits in `main` (Merge-Commit `52aeafedc386`). **Neu:** Der separate Feature-Branch `feature/kaufland-offline-safety-hardening-20261027` enthält erweiterte Bon-/Rabattabstimmung, eine strenge EAN-**und**-Packungszuordnung sowie ein lokales SQLite-Ledger mit atomarer Dubletten- und Preiszeilenspeicherung. Diese Erweiterungen sind **noch nicht nach `main` gemergt und nicht in Home Assistant installiert**.

Ein Bon wird für automatische Preisberechtigung nur vorgemerkt, wenn die Cent-Summen stimmen, keine Rabatte/Rückgaben vorhanden sind und die ausdrücklich bestätigte EAN-Packungsvariante exakt passt. Ohne Gesamtbetrag oder bestätigte Packung bleibt nur die kontrollierte Vorschau. Das lokale SQLite-Ledger ist **kein** serverseitiger HA-Import und führt keine API-, Konto- oder HA-Aufrufe aus. Deutsche Card-XTRA-API-Kompatibilität/Nutzungserlaubnis bleiben ungeklärt.

Sicherheitsvertrag, Einschränkungen und Tests: [Offline-DE-Dokumentation](docs/kaufland-de-offline-phase-b.md). Merge und HA-Eingriffe benötigen gesonderte Freigaben.

---



## Kaufland: sicherer Offline-Bonimport / gesperrter API-Adapter – Feature-Branch

**Stand:** Nur auf dem Feature-Branch feature/kaufland-receipts-safe-import-20261026. Auf main und in Home Assistant verbleiben Backend **0.6.4** und Flex-Karte **1.11.3**. Kein Merge und kein HA-Rollout im Rahmen dieser Umsetzung.

**Stufe 1 – lokal und kontrolliert:** Ein offline ausführbares Werkzeug unter tools/kaufland_receipt_import.py liest einen zuvor selbst heruntergeladenen, textbasierten deutschen Kaufland-Bon als PDF. Es verlangt die exakte, extern am Produkt geprüfte EAN sowie den bezahlten Einzelpreis für jede gewünschte Position. Ohne ausdrücklich eingegebenes Bestätigungswort **IMPORTIEREN** entsteht keine Datei. Das resultierende JSON enthält ausschließlich die bereits unterstützten Felder EAN, Händler, historischer Preis, Kaufdatum und Rabattkennzeichen.

Installation auf einem vertrauenswürdigen privaten Rechner mit Python 3.11 oder neuer:

    python -m pip install pypdf==6.21.2
    python tools/kaufland_receipt_import.py /privat/bon.pdf --out /privat/kaufland-import.json

**Wichtig:** Dies ist ein lokales Kommandozeilenwerkzeug, **noch kein PDF-Upload im Home-Assistant-Dashboard**. Die erzeugte Datei muss anschließend über den vorhandenen HA-Dienst einkaufsliste.import_receipt_prices manuell als lines_json übertragen werden. Die Nutzung des Werkzeugs verbindet sich weder mit Kaufland noch mit Home Assistant. Der Dienst erfordert die bekannte entry_id. Bondatei und JSON nie in GitHub oder fremden Online-Systemen ablegen.

**Parser- und Datenschutzgrenzen:** Maximal 500 KiB PDF, fünf Seiten, 35.000 Textzeichen und 75 Positionen; deutsche Text-PDFs mit Bon-Datum, Filiale, Kasse, Bonnummer und Artikelübersicht. Mengen- und Positionsbeträge, Rabattzeilen und Bonsumme müssen centgenau übereinstimmen. Bild-PDFs, verschlüsselte Dateien und nicht erkannte Layouts werden abgewiesen. Kein OCR, keine Ableitung von EANs aus Produktnamen. Pfand, Leergut, Rückgaben und unklare Gewichtspositionen dürfen nicht als positive Packungspreise übernommen werden. Bei Rabatten muss der endgültig bezahlte Einzelpreis vom Nutzer selbst verifiziert werden. Speichern ausschließlich bereits bestätigter Artikel; die Roh-PDF und persönliche Bonangaben bleiben außen vor.

Ein lokaler, nur aus einem SHA-256-Fingerabdruck bestehender Bon-Dublettenindex verhindert den erneuten Export derselben Belegkennung auf demselben Rechner. Zieldateien werden mit privaten Dateirechten 0600 **ohne Überschreiben** erzeugt. **Noch nicht implementiert:** eine unabhängige serverseitige Dublettenprüfung nach manueller Übergabe desselben JSON an den HA-Dienst; deshalb den Importdienst nicht mehrfach mit derselben Datei aufrufen. Das Programm verarbeitet keine echten Bons im CI.

**Stufe 2 – API-Vertrag gesperrt:** Das Modul custom_components/einkaufsliste/kaufland_receipt_api.py enthält ausschließlich die Validierung bereits vorliegender **synthetischer** DE/EUR-Transaktionsdaten. Es ist standardmäßig deaktiviert; jeder Aufruf der Abruffunktion schlägt ohne Netzwerk, Login, Passwort oder Tokens fehl. Deutsche Card-XTRA-API-Kompatibilität und Nutzungserlaubnis sind nicht nachgewiesen. Kein automatischer Abruf und keine Hintergrundsynchronisierung.

**Testabdeckung:** Offline-Regression für Bonsummen, Mengen, Pfand, Rückgaben, Rabatte, Datums- und EAN-Validierung, explizite Einwilligung vor Export, lokale Dublettenprüfung, gesperrte API und ungültige API-Antworten. Noch notwendig vor produktiver Nutzung: reales deutsches Bonlayout anonymisiert verifizieren, Browser-/HA-Oberfläche separat planen und testen, Nutzungsbedingungen einer offiziellen API klären.

---


## dm-Proteinriegel sofort in der Erstsuche – 0.6.4 / Flex 1.11.3 (Feature-Branch)

**Status:** Nur auf dem Feature-Branch als Pull Request; **nicht nach `main` gemergt, nicht in Home Assistant installiert**. Stand vor diesem PR: GitHub `main` und HA Backend **0.6.3**, Flex-Karte **1.11.2**. Für Merge und Live-Installation sind jeweils separate ausdrückliche Freigaben erforderlich.

**Nutzerproblem:** Der im offiziellen dm-Katalog bestätigte **Sportness Proteinriegel 60 %, Caramel Toffee Crisp, 45 g** (EAN `4066447319637`) erscheint bei `Toffee Crisp`, aber nicht in den ersten 15 Treffern von `Proteinriegel` beziehungsweise `Proteinrigel`. Der bisher notwendige Button zum Nachladen löst die erwartete Erstsuche nicht.

**Änderung im manuellen dm-Produktdialog:**
- Für die Kategorie **Proteinriegel** einschließlich der kanonisierten Eingabe **Proteinrigel** führt **die erste explizite Suche höchstens zwei offizielle dm-Abfragen** aus: den eigentlichen Begriff und die bereits nachweislich hilfreiche Sorte `Toffee Crisp`. Andere Kategorien behalten **einen** regulären dm-Aufruf.
- Zusätzliche Treffer werden nach tatsächlich validierter **EAN** gegen die Haupttreffer dedupliziert, nach Artikelkategorie sowie gegebenenfalls ausdrücklich genannter Marke gefiltert, relevant sortiert und **vor** den übrigen Treffern auf der ersten Seite angezeigt. Ein sichtbarer Hinweis nennt die Zahl der ergänzten Sorten. Weder ein bestimmter EAN noch ein Preis wird fest einprogrammiert oder automatisch ausgewählt.
- **„Weitere dm-Sorten suchen“** bleibt optional: Es ruft im Erfolgsfall nacheinander nur die **noch nicht verwendeten** Sortenbegriffe Cookie, Pistazie und Peanut ab; jeweils maximal **ein weiterer dm-Aufruf pro angeforderter Seite**. Die Anbieter-Schnittstelle bietet nach bisherigem Kenntnisstand keine native Katalog-Pagination und es besteht keine Vollständigkeitsgarantie.
- Schlägt nur die optionale erste Sortenabfrage fehl, bleiben die regulären Treffer verfügbar und der fehlgeschlagene Sortenbegriff kann über die nächste manuelle Seite erneut abgefragt werden. Gleiche kanonisierte Begriffe teilen einen **5-Minuten-RAM-Cache** (maximal zwölf Suchbegriffe) und einen Aufruf-Lock je Begriff zur Vermeidung paralleler Mehrfachabfragen.
- **Unveränderte Sicherheitsgrenzen:** Strenge GTIN-/EAN-Validierung, offizieller dm-HTTPS-Produktlink, positiver EUR-Onlinepreis und ausdrückliche manuelle Produktauswahl; **keine automatischen Preiszuordnungen**, keine garantierten Filialpreise. Kaufland, Open Food Facts, Bonpreise, persönliche Einkaufslisten und Favoriten bleiben unverändert.
- Regressionstests prüfen den echten bestätigten EAN-Grenzfall, beide Schreibweisen, Deduplizierung, Sorten-Paginierung, Markenfilter, begrenzte Aufrufzahl, Cache-Laufzeit und parallele Zugriffe sowie den sichtbaren Erstseiten-Hinweis der Flex-Karte. Ein realer HA-Browsertest erfordert einen späteren separat freigegebenen Rollout.

Die folgenden früheren Versions- und Statusabschnitte beschreiben den **damaligen** Projektstand, nicht die aktuell installierte Version.

---


## dm-Tippfehler und Suchdialog 0.6.3 / Flex-Karte 1.11.2 (Feature-Branch)

**Stand:** Dieser Fix liegt ausschließlich auf dem Feature-Branch zur PR-Prüfung. `main` und die installierte Home-Assistant-Integration bleiben **Backend 0.6.2 / Flex-Karte 1.11.1**; keine automatische Installation. Merge und HA-Rollout benötigen jeweils eine eigene ausdrückliche Freigabe.

**Problem:** Die dm-Produktsuche nach `Proteinrigel` (Tippfehler ohne **e**) aktiviert in Version 0.6.2 keine zusätzlichen Sorten-Seiten. Bei Produktwahl startet die Karte außerdem trotz dm-Marktauswahl oft im unabhängigen Open-Food-Facts-Reiter **Alle Produkte**. Zusätzliche dm-Sorten erscheinen bislang am Ende der Liste, außerhalb des sichtbaren Bereichs.

**Änderung:**
- Nur die eigenständige, bestätigte Schreibvariante `Proteinrigel` wird vor **manuellen dm-Abfragen** zu `Proteinriegel` normalisiert (auch in zusammengesetzten Suchanfragen, nicht in längeren Wörtern). Die vorhandenen gezielten Sorten-Abfragen bleiben nutzbar und werden mit der korrekten Schreibweise im bestehenden 5-Minuten-Suchcache geteilt.
- Bei Öffnen einer bereits dm-zugeordneten Produktauswahl und beim Wechsel des Markts zu **dm** aktiviert die Karte automatisch den Reiter **dm Online**. Der Reiter **Alle Produkte** bleibt jederzeit manuell wählbar. Andere Märkte bleiben unverändert.
- **Weitere dm-Sorten suchen** erscheint direkt unter dem Sucheingabefeld statt erst unter 15 Produkten. Nachgeladenen, EAN-deduplizierten Produkten wird der Anfang der Ergebnisliste zugewiesen; ein Statushinweis nennt die Zahl zusätzlicher Treffer.
- Unverändert: Ein dm-Katalogtreffer ist kein garantierter Filialregalpreis. **Preisübernahme nur nach expliziter Produktwahl und exakter gültiger EAN**; strenge dm-HTTPS-URL-, EUR- und GTIN-Prüfung, kontrollierte zusätzliche MCP-Abfragen. Einkaufslisten, Favoriten, Kaufland, persönliche Daten und Home Assistant werden auf dem Branch nicht verändert.
- Regression: Tippvarianten einschließlich Vollwortgrenze und unveränderter Abfragemenge, dm-Reiter bei Öffnen/Marktwechsel, Ergebnisreihenfolge, Duplikate, bestehende OFF-Reiter- und Bonpreisfunktionen.

**Einführungsgrenze:** Keine Änderung am laufenden Home Assistant vor gesonderter Installationsfreigabe. Nach einem separat freigegebenen Merge kann die installierte Flex-Karte weiterhin eine harte Browser-Aktualisierung benötigen.

---


## dm-Sucherweiterung 0.6.2 / Flex-Karte 1.11.1 (Feature-Branch)

**Status:** Nur auf dem Feature-Branch, noch **nicht** nach `main` gemergt und **nicht** in Home Assistant installiert. Installiert bleiben Backend 0.6.1 und Flex-Karte 1.11.0. Merge und HA-Rollout benötigen jeweils eine zusätzliche ausdrückliche Freigabe.

Die offizielle dm-MCP-Suche liefert nur eine begrenzte semantische Ergebnismenge (beobachtet: 15 Treffer). Native Seitenparameter sind im bisher verwendeten Integrationsvertrag nicht belegt. Die Anwendung behauptet daher keine dm-Paginierung: Für den belegten Grenzfall **Proteinriegel** bietet sie **Weitere dm-Sorten suchen** an. Jede zusätzliche angeforderte Seite stößt genau eine weitere offizielle, bewusst eingegrenzte Suchanfrage an (zunächst "Toffee Crisp", danach Cookie, Pistazie, Peanut). Andere Suchkategorien bleiben beim bisherigen einen Aufruf.

- Gefundene dm-Artikel werden weiterhin streng auf EAN, positiven EUR-Preis und offiziellen HTTPS-dm-Link geprüft. Zusätzliche Seiten werden auf die gesuchte Kategorie bzw. ausdrücklich genannte Marke gefiltert; Duplikate werden an bereits angezeigten EANs entfernt und wörtlich relevante Artikel bevorzugt.
- Kurzlebiger Cache je Home-Assistant-Konfiguration: 5 Minuten und maximal 12 Suchbegriffe. Keine privaten Einkaufslisten, Artikelzuordnungen oder Zugangsdaten werden im Suchcache gespeichert. Die normale Suche löst weiterhin genau einen dm-Aufruf aus.
- Nachgewiesener Grenzfall: **Sportness Proteinriegel 60 %, Caramel Toffee Crisp, 45 g**, EAN `4066447319637`, wurde im offiziellen dm-Katalog für `Toffee Crisp` gefunden, aber nicht unter den ersten 15 für `Proteinriegel`. Der Testpreis aus dem öffentlichen dm-Katalog betrug **0,95 €**.
- Die Ergänzungen garantieren **keine vollständige Katalogabdeckung**. Ein Preis wird nur für eine **ausdrücklich ausgewählte EAN** übernommen. dm-Onlinepreise sind keine bestätigten Filialregalpreise. Kaufland, Einkaufslisten, Favoriten und Bestellfunktionen bleiben unverändert.

Die darunter stehenden früheren Statusmeldungen sind historische Entwicklungsstände.

---


## dm-Onlinepreise – Parser-Korrektur 0.6.1 (zur PR-Abnahme)

**Status:** Nur Feature-Branch, noch nicht nach `main` gemergt oder in Home Assistant installiert. Die aktuell installierte Home-Assistant-Version bleibt 0.6.0 mit Flex-Karte 1.11.0.

Die offizielle dm-MCP-Schnittstelle `https://mcp.dm.de/mcp` liefert ihre `searchProducts`-Antworten aktuell als **JSON mit einem TOON-Texttabelleninhalt** (`structuredContent.result`). Der bisherige Adapter von 0.6.0 verarbeitete nur JSON-Produktlisten und meldete daher trotz erfolgreicher Suche null verwertbare Produkte. Zusätzlich sucht die dm-Schnittstelle nach Produktnamen semantisch: Eine alleinige EAN-Abfrage lieferte beim öffentlichen Live-Test nicht zuverlässig die exakte Ware.

**Version 0.6.1 behebt beides:**
- Validierten TOON-Tabelleninhalt strikt nach den offiziellen Spalten (GTIN, Produktbezeichnung, Preis, dm-HTTPS-Link) einlesen, inklusive deutschem Dezimalformat wie `1,75 €`.
- Den eigenen erklärenden TOON-Nachspann des Servers ausschließlich **nach** den deklarierten Produktzeilen ignorieren. Freitext, unerwartete Tabellenspalten, fehlerhafte Preiswerte und mehrdeutige EAN-Duplikate werden weiterhin verworfen.
- Für die automatische Preisaktualisierung nur den **öffentlich katalogisierten Namen/Marke des zuvor ausdrücklich bestätigten Produkts** als Suchbegriff senden und den Preis ausschließlich dann übernehmen, wenn die zurückgelieferte **EAN exakt übereinstimmt**. Der ursprüngliche Text der Einkaufsliste und der gesamte Einkaufszettel werden nicht an dm gesendet.
- dm-Onlinepreise bleiben ausdrücklich **keine garantierten aktuellen Filialregalpreise**. Fehlende/ungültige Treffer bleiben `Preis unbekannt`; niemals einen Preis aus ungeprüfter Textähnlichkeit übernehmen.

**Verifizierung:** Eine isolierte, lesende öffentliche dm-MCP-Protokollprobe vom 26.10.2026 hat 15 korrekt dekodierte Produkte gezeigt. Für eine konkret bekannte EAN wurde über die gezielte Namenssuche ein exakter Treffer mit einem echten dm-Onlinepreis von 1,75 € nachgewiesen. Python-Regressionstests prüfen die JSON-TOON-Hülle, deutsche Preisdarstellung, Antwort-Fußtexte, fehlerhafte URLs/EANs und Namensabfrage.

**Offen:** Kein neuer HA-Rollout ohne ausdrückliche separate Freigabe; vor Installieren vollständige Backup-Prüfung und anschließend produktgenaue dm-Liveprüfung in Home Assistant, ohne bestehende Warenlisten/Favoriten zu verändern. Die Flex-Karte 1.11.0 erfordert für diesen Backend-Fix keine Änderung.

---

## Preisquellen-Ausbau 0.6.0 / Flex-Karte 1.11.0 (Feature-Branch)

**Status:** Implementierung zur PR-Abnahme; noch **nicht** in `main` gemergt oder in Home Assistant installiert. Ältere Installationsabschnitte darunter dokumentieren historische Versionen. Die aktuelle Installation in HA läuft separat und darf nur nach ausdrücklicher Freigabe direkt über autorisierten Dateizugriff aktualisiert werden. **Kein HACS.**

### Drei klar getrennte Preisarten

1. **dm-Onlinepreise:** Im Produktdialog Markt **dm** wählen, dann im Reiter **dm Online** ausdrücklich suchen und den eindeutigen Artikel mit EAN auswählen. Der bestehende offizielle dm-MCP-Adapter ruft für diese exakte EAN einen aktuellen Online-Katalogpreis ab, wenn die Antwort mit GTIN, positivem Preis und offizieller HTTPS-dm-Produktseite verifiziert werden kann. **Kein garantierter Preis oder Bestand einer bestimmten dm-Filiale.** Der Produktdialog sendet einen Suchbegriff nur bei ausdrücklicher Suche; die automatische Preisabfrage sendet nur die bestätigte EAN. Das Live-Antwortformat des dm-MCP-Dienstes und seine Stabilität müssen nach dem gesondert freizugebenden Rollout geprüft werden.
2. **Open Prices – Normalpreis-Beobachtung:** Nur für manuell bestätigte EANs. Beobachtungen müssen belegbar sein (Proof, Filiale, EUR, Produkt-EAN), von einem passenden deutschen Händler stammen und explizit `price_is_discounted=false` aufweisen. Maximal **90 Tage** alte Einträge werden als **historische Beobachtung mit Kauf-/Erfassungsdatum** kenntlich gemacht (nicht als heutige Regalpreise). Ohne Flag, belegten Händler oder gültiges Datum kein Preis. Open Prices: <https://prices.openfoodfacts.org/>, Datenlizenz ODbL.
3. **Eigenes lokales Preisarchiv:** Tatsächlich bezahlte Preise können pro Produktpackung mit **EAN, Händler und Kaufdatum** lokal gespeichert werden. Im Produktdialog erscheint nach bestätigter EAN **„Bonpreis speichern“**. Die Flex-Karte markiert die Ausgabe mit **≈** und einem Herkunftshinweis. Eigene Bonpreise werden nur verwendet, wenn kein offizieller dm-Onlinepreis vorliegt; bei gleichzeitig vorhandenen Open-Prices-Normalpreisen gewinnt die jüngere historische Beobachtung. Rabattierte Bonpreise sind ausdrücklich als solche markiert. Diese Werte sind **kein aktueller Filialpreis**.

Die Karte zeigt niemals einen Preis nur aufgrund eines ähnlichen Produktnamens. Bei Kaufland bleiben die bestätigten Parse.bot-Aktionen und deren Artikelidentitätsprüfung unverändert. Unbekannte Preise bleiben unbekannt. Für ALDI und nahkauf entsteht dadurch **kein** vollständiger regulärer Filialpreiskatalog.

### Kassenbon-Import ohne Hochladen persönlicher Bons

Das Preisarchiv liegt im lokalen Home-Assistant-Integrationsspeicher (`Store`) und wird **nicht an einen Cloud-Preisprovider, GitHub oder den Chat gesendet**. Es werden weder Bonbilder noch Namen, Zahlungsdaten oder komplette PDF-Dateien gespeichert. Ein automatisches Auslesen von Kaufland-Card-/REWE-eBon-PDFs ist **nicht** Bestandteil dieser Version; deren Positionen müssen derzeit ausdrücklich manuell übertragen oder in eine kleine JSON-Datei ohne persönliche Angaben umgewandelt werden.

Unter **Entwicklerwerkzeuge → Aktionen** kann ein Preis gespeichert werden:

```yaml
action: einkaufsliste.record_receipt_price
data:
  entry_id: "DEINE_EINKAUFSLISTE_ENTRY_ID"
  product_code: "4006381333931"  # Beispielcode durch den echten Barcode ersetzen
  market: kaufland
  price_eur: "1.49"
  purchased_on: "2026-10-25"
  discounted: false
```

Für mehrere Positionen den Text einer zuvor lokal vorbereiteten JSON-Datei in `einkaufsliste.import_receipt_prices` unter `lines_json` einfügen. Maximal 50 Zeilen pro Aufruf, 30.000 Zeichen, exakte EAN-8/EAN-13, Datum, EUR-Preis je Packung und Händler. Zusätzliche personenbezogene Felder werden abgewiesen. Beispiel für **den Inhalt der JSON-Datei**, nicht für einen vollständigen eBon:

```json
[
  {
    "product_code": "4006381333931",
    "market": "kaufland",
    "price_eur": "1.49",
    "purchased_on": "2026-10-25",
    "discounted": false
  }
]
```

Über `einkaufsliste.list_receipt_prices` mit `entry_id` und `product_code` können maximal 50 archivierte Positionen samt interner ID abgefragt werden. `einkaufsliste.remove_receipt_price` löscht ausschließlich die angegebene ID. Der Archivspeicher ist auf 3.000 Zeilen begrenzt; er verwirft keine älteren Datensätze automatisch. Backups und die persönlichen Bons bleiben in Home Assistant; für Änderungen und Löschungen gelten die üblichen ausdrücklichen Freigaben.

### Tests und Rollout

Offline: `python -m unittest discover -v`, `python -m compileall -q custom_components`, `node --check custom_components/einkaufsliste/www/einkauf-flex-card.js`, `node test_einkauf_flex_reset.cjs` und `node test_einkauf_flex_receipts.cjs`. Vor einem Live-Rollout: CI und PR abnehmen, HA-Versionsstand und Backup prüfen, Integration **0.6.0** und Kartenressource **1.11.0** direkt installieren, HA kontrolliert neu starten und Browser-Hard-Reload. Live-Tests mit exakt bestätigter dm-EAN, privatem Testbonpreis, nicht rabattierter Open-Prices-Beobachtung, Verfall/Aktualität, Rücksetzung und unveränderten Favoriten. **Separater Installationsauftrag erforderlich.**

---

## Live-Test der Oberfläche (bereits in Home Assistant)

Im HA-Menü gibt es das **separate Dashboard „Einkaufsliste Test“** (Pfad: `/einkaufsliste-test/preise`). Es verwendet derzeit `todo.einkauf_favoriten` als Demonstration mit echten Listeneinträgen, **ohne Einkaufspreise zu erfinden**. Produktname und Preisfeld stehen in derselben Zeile. Das Abhaken eines Produkts wird an `todo.update_item` gesendet. Nach Änderungen kann über ⟳ neu geladen werden. Für andere Listen ist die Kartenkonfiguration auf `todo_entity: todo.wocheneinkauf` oder eine andere vorhandene todo-Entität änderbar. Die im Dashboard registrierte Kartenressource ist eine eigenständig hinterlegte Inline-JavaScript-Datei. Bei Fehlern oder leerer Liste steht ein Hinweis statt eines Fantasiepreises.

**Browser nach der Bereitstellung neu laden** (ggf. mit Strg+Umschalt+R). Die Dashboard-Ansicht ist live in Home Assistant vorhanden, die aktualisierte Python-Backendintegration **nicht** installiert.

## Backend-Installation nach Freigabe und Merge

Die Integrationsdateien liegen in `custom_components/einkaufsliste/`. Sie müssen nach `<HA-Konfigurationsordner>/custom_components/einkaufsliste/` installiert, Home Assistant neu gestartet und über **Einstellungen → Geräte & Dienste → Integration hinzufügen → Einkaufsliste Preisvergleich** konfiguriert werden. Dazu ein bis zwei Märkte (`dm,kaufland,aldi,nahkauf`) und die passende bestehende `todo.*`-Entität festlegen.

Die Lovelace-Karte liegt in `custom_components/einkaufsliste/www/einkaufsliste-price-card.js`. Wenn sie nicht bereits wie in der Testinstanz als Inline-Ressource registriert ist, nach `/config/www/einkaufsliste-price-card.js` kopieren und über **Einstellungen → Dashboards → Ressourcen** als `/local/einkaufsliste-price-card.js` (JavaScript-Modul) registrieren. Beispielkarte:

```yaml
type: custom:einkaufsliste-price-card
todo_entity: todo.einkauf_favoriten
# price_sensor: sensor.einkaufsliste_preisubersicht   # Optional
```

Die Karte findet ihren passenden Sensor auch automatisch am Attribut `todo_entity`, wenn die Backendintegration installiert ist. Sensorpreise und Markt erscheinen direkt neben dem Produkt. Unbekannte Preise werden als Strich angezeigt.

## Preisquellen

1. **Verifizierter HTTPS-JSON-Feed** aus der bestehenden Integration: Abfrage alle 30 Minuten, Preis maximal zwölf Stunden alt, exakte Variante, geprüfte Quelle.
2. **Open Prices (Open Food Facts, Crowdsourcing):** öffentlicher REST-Endpunkt `https://prices.openfoodfacts.org/api/v1/prices`. Der Adapter fragt für **zuvor ausdrücklich zugeordnete EAN-8/EAN-13** gemeldete Preise ab. Er akzeptiert nur belegte, höchstens vom Vortag stammende EUR-Produkte in deutschen Filialen mit erkennbarem Händler (dm, Kaufland, Aldi, Nahkauf). Anzeigen werden als **„gemeldet“** gekennzeichnet. Preise können trotzdem schon geändert sein. Die Preise müssen für eine Produktvariante explizit mit EAN verknüpft werden; **keine unsichere Zuweisung nur über Textähnlichkeit**.

Für die EAN-Verknüpfung (nach Backendinstallation):

```yaml
action: einkaufsliste.link_barcode
data:
  entry_id: "KONFIGURATIONS-ID"
  variant_id: "chicken.raw.fillet"
  barcode: "EAN-13-DES-TATSAECHLICHEN-ARTIKELS"
```

Dies ist bewusst **keine frei verfügbare Vollabdeckung** aller Händler. Ohne belegtes Sortiment oder EAN sind Preise weiterhin unbekannt. Ein direkter dm-MCP-Adapter ist **nicht** eingebaut, obwohl dm eine offizielle MCP-Schnittstelle mit Produktsuche und Preisen bereitstellt (<https://mcp.dm.de/>). Es ist auch keine verlässliche allgemeine Filialpreis-API für Kaufland, Aldi oder Nahkauf bestätigt. Keine automatischen Händler-Preise behaupten, solange die Händlerabdeckung nicht nachgewiesen ist.

## Produkterkennung

`product_catalog.py` ist ein kleiner, erweiterbarer Katalog mit eindeutigen Varianten wie „Hähnchenbrustfilet“ und „Hähnchenbrust-Aufschnitt“. Beim mehrdeutigen Namen „Hähnchenbrust“ liefert er eine Auswahl; eine gespeicherte Zuordnung kann über `einkaufsliste.choose_variant` angelegt werden. Die EAN-Validierung verhindert Tippfehler, ersetzt aber **nicht** die manuelle fachliche Zuordnung. Produktmatching ist noch nicht vollständig für beliebige Händlerprodukte.

## Entwicklerprüfung

```sh
python -m unittest discover -v
python -m compileall -q custom_components
node --check custom_components/einkaufsliste/www/einkaufsliste-price-card.js
```

**Datenschutz:** Die eigentliche Einkaufsliste bleibt lokal. Die Integration sendet nur zuvor hinterlegte Barcodes an Open Prices bzw. lädt optional einen vorkonfigurierten Preisfeed. Der Inhalt der Einkaufsliste wird nicht an Händler gesendet.

**Abnahme noch ausstehend:** Das Home-Assistant-Dashboard ist gespeichert, ein Browser-Screenshot ist mit der aktuellen HA-Verbindung nicht möglich. Eine vollständige Backendinstallation und echte Händlerpreis-Abdeckung wurden noch nicht verifiziert.

## Ausbau: HACS und direkter dm-Produktabruf (PR für Version 0.2.0)

Das Repository enthält jetzt eine `hacs.json` und eine aktualisierte Integrationsversion. Für **private** GitHub-Repositories muss die verbundene HACS-GitHub-Anmeldung das Repository lesen dürfen; die bloße Existenz der Metadaten garantiert keine Installation. Bei fehlendem HACS-Zugriff können die Dateien aus `custom_components/einkaufsliste/` mit Studio Code Server oder File Editor manuell nach `/config/custom_components/einkaufsliste/` kopiert werden. Eine bestehende Installation vorher sichern, Home Assistant nach Dateikopien neu starten, Integration unter „Geräte & Dienste“ hinzufügen und den Sensor überprüfen. **Die Dateikopien und der Neustart sind in dieser Sitzung noch nicht erfolgt.**

Der neue `dm_mcp.py`-Adapter fragt den offiziellen dm-MCP-Server über das Tool `searchProducts` mit einer zuvor bestätigten EAN ab. Die Preisanzeige akzeptiert nur strukturierte JSON-Produkte mit exakt übereinstimmender GTIN, positivem Zahlenpreis und offizieller HTTPS-dm-Produktseite. Das Produkt wird als **dm · online** angezeigt und ist ausdrücklich **kein bestätigter Preis einer bestimmten Filiale**. Antworten in anderen oder unklaren Formaten führen zu keinem Preis. Die Live-Antwortstruktur/Verfügbarkeit des Servers wurde noch nicht an Home Assistant validiert. Es werden nur ausdrücklich lokal gespeicherte Barcodes an dm übermittelt, keine vollständigen Einkaufslisten.

Die Preis-Karte bietet bei mehrdeutigen Begriffen ein Dropdown direkt am Artikel. Das Dropdown wird erst nutzbar, wenn die Backendintegration installiert ist und den passenden Preisübersichtssensor samt Variantenkandidaten bereitstellt. Entscheidungen werden per `einkaufsliste.choose_variant` lokal gespeichert. Die in Home Assistant angelegte separate Ansicht `/einkaufsliste-test/preise` verwendet weiterhin die bestehende Liste `todo.einkauf_favoriten` und bleibt auch ohne Backend als Preisplatzhalter nutzbar.

Das offene **Datenproblem** bleibt: Ohne identifizierte Einzelartikel/EAN bzw. überprüfte Händlerfeeds keine verlässlichen Preise. Für Aldi, Kaufland und Nahkauf liefert Open Prices punktuelle belegte Beobachtungen, jedoch keine vollständigen tagesaktuellen Filialpreiskataloge. Preisquelle und Aktualität immer anzeigen; keine fehlenden Preise erfinden.


## Kaufland Erfurt T.E.C.: Parse.bot-Filialaktionen (Integration 0.3.0)

**Filiale:** Kaufland Erfurt-Daberstedt (T.E.C.), Hermsdorfer Straße 4, 99099 Erfurt, ID **DE5233**.

Der Drittanbieter [Parse.bot Kaufland API](https://parse.bot/marketplace/d8526014-c2b3-4d59-914b-be4f815adab5/kaufland-de-api) stellt mit dem GET-Endpunkt
`https://api.parse.bot/scraper/e55f8db6-78ff-4b7c-ab09-dcea5a2e8b37/get_offers_by_store?store_id=DE5233`
strukturierte **Filialaktionsangebote** bereit. Dies sind keine bestätigten Kassenzettelpreise oder regulären Regalpreise. Eine eigenständig über Parse.bot getestete Antwort für DE5233 enthielt am 25.10.2026 **711** Angebotspositionen. Ein automatischer Abruf aus Home Assistant ist noch nicht live abgenommen.

### Einrichten nach gesonderter Merge- und HA-Installationsfreigabe

1. Integration und JS-Kartendatei aktualisieren; vor einer HA-Installation die bestehende Version sichern.
2. Unter **Einstellungen → Geräte & Dienste → Einkaufsliste Preisvergleich → Konfigurieren** den Markt `kaufland` wählen; für `kaufland_store_id` `DE5233` eintragen.
3. Im Passwortfeld `parsebot_key` den **persönlichen Parse.bot-API-Key** direkt in Home Assistant hinterlegen. Feld bei späteren Änderungen leer lassen, um den gespeicherten Schlüssel zu behalten. Niemals Schlüssel per Chat oder GitHub übertragen.
4. Aktualisierten Preisübersichtssensor und Karte prüfen. Die Karte zeigt Vorschläge zu einzelnen Einkaufsartikeln, wenn eine eindeutige Produktvariante feststeht. **Erst nach manuellem Auswählen einer konkreten Kaufland-Artikelnummer** wird ein Aktionspreis angezeigt. Mehrdeutige Einkaufsbegriffe zuerst über die bereits vorhandene Variantenauswahl klären.

Die Liste `todo.einkauf_favoriten` und die Checkboxen bleiben erhalten. Die Automatik ändert keine Einkaufslisteneinträge.

### Vollständiges Beispiel für manuelle Zuordnung

Falls die Kartenauswahl nicht genutzt wird, kann eine **zuvor überprüfte** Artikelnummer über **Entwicklerwerkzeuge → Aktionen** zugeordnet werden. Die `entry_id` stammt aus dem HA-Preisübersichtssensor, dessen Attribut `entry_id` angezeigt wird.

```yaml
action: einkaufsliste.link_kaufland_offer
data:
  entry_id: "DEINE_TATSAECHLICHE_KONFIGURATIONS_ID"
  variant_id: "eggs.ten"
  article_no: "01192993"
```

Beispiel: `01192993` war am 25.10.2026 die vom Nutzer abgerufene Kaufland-`kl_nr` für zehn Freilandeier Größe L. Das ist nur eine **konkret zu bestätigende Zuordnung**, keine universelle Eier-Auswahl.

Zuordnung entfernen:

```yaml
action: einkaufsliste.unlink_kaufland_offer
data:
  entry_id: "DEINE_TATSAECHLICHE_KONFIGURATIONS_ID"
  variant_id: "eggs.ten"
```

### Verlässlichkeit, Ausgaben und Datenschutz

- Der Key wird ausschließlich als Home-Assistant-Konfigurationseintrag gespeichert, nicht in Sensor-Attributen, Lovelace, GitHub oder Protokollen ausgegeben. Die HA-Konfigurationsspeicherung ist **nicht als verschlüsselt garantiert** zu betrachten; sichere Zugriffsrechte und HA-Backups.
- Nur bei Markt `kaufland` und hinterlegtem Schlüssel wird der Drittanbieter aufgerufen. Erfolgreiche Abfragen werden während des laufenden HA-Prozesses für maximal 24 Stunden gecacht; bei Fehlern wird höchstens stündlich neu versucht. **Nach HA-Neustart kann sofort ein weiterer kostenpflichtiger API-Abruf erfolgen.**
- Vor/nach Ablauf des vom API-Produkt gelieferten `valid_from`/`valid_to` wird es nicht angezeigt; Produkte ohne eindeutige Einheiten, Preis oder Artikelnummer werden ignoriert. Ein Artikel muss exakt einer manuell gespeicherten Variante zugeordnet sein; mehrdeutige Preise werden verworfen.
- Nur Anzeigen: „Kaufland · Aktion bis … · Parse.bot“. Keine Filial-Verfügbarkeitsgarantie. Kein Verkaufspreis ohne verifizierte Zuordnung.
- API-Limits, Preise, Nutzungserlaubnis und Drittanbieter-Ausfälle gesondert kontrollieren.
- Sensor-Attribute zur Diagnose: `kaufland_store_id`, `kaufland_api_configured` (Boolean), `kaufland_offer_count`, `kaufland_last_checked`, `kaufland_fetch_error`, `kaufland_article_links_count`.


## Produktauswahl je Einkaufsartikel und Markt (PR, Version 0.4.0)

**Tatsächliche Einkaufsquelle:** Die bisherige Favoritenliste ist `todo.einkauf_favoriten` (nur gespeicherte Kategorien/Favoriten); die Einkauf-Flex-Karte schreibt Artikel nach `todo.wocheneinkauf`. Die laufende 0.3.0-Preisintegration wurde ursprünglich mit der Favoritenliste eingerichtet. Die neue Version erlaubt deshalb, in **Einstellungen → Geräte & Dienste → Einkaufsliste Preisvergleich → Konfigurieren** das Feld **Aktuelle Einkaufsliste** auf `todo.wocheneinkauf` umzustellen, ohne den Parse.bot-Schlüssel zu verlieren. Die bisherige Favoritenliste wird **nicht** verändert.

Die vorhandene, aus Home Assistant gesicherte Flex-Karte v1.8.0 liegt jetzt versioniert unter `custom_components/einkaufsliste/www/einkauf-flex-card.js` als v1.9.0 mit diesen Erweiterungen:

- Für jeden offenen Einkaufsartikel (unabhängig davon, ob über Favoriten oder Such-/Texteingabe hinzugefügt) ein kleiner **Etikett-Button** neben dem Namen.
- Dialog mit separater Händlerwahl und Produktsuche; angezeigte Einträge tragen **Produktname, Einheit/Packung, nachgewiesenen Aktionspreis, Gültigkeit und Markt**. Derzeit nur für den konfigurierten Kaufland-Markt (DE5233); dm/Aldi/nahkauf können als Präferenz gespeichert werden, haben aber noch keine bestätigte Angebotskatalogsuche.
- Auswahl eines konkreten Kaufland-`kl_nr`-Artikels oder nur einer Händlerpräferenz. Diese wird **pro normalisiertem Einkaufseintragsnamen**, nicht global pro Variante, dauerhaft im vorhandenen lokalen HA-PreferenceStore gespeichert. Bei erneutem Hinzufügen desselben Namens wird die Entscheidung wieder angewandt, kann aber jederzeit per Button geändert werden.
- Gezeigt werden nur eindeutige, gültige Kaufland-Aktionsangebote aus dem bereits bezahlten 24h-API-Cache. Der Suchdialog löst **keine zusätzlichen Parse.bot-Anfragen** aus und übernimmt **niemals automatisch** ein ähnlich klingendes Produkt.
- Wenn das Angebot abläuft oder nicht mehr in der Filiale vorhanden ist, bleibt der gewählte Markt/Artikelname erhalten, der Preis aber **unbekannt**. Keine behaupteten regulären Kassenpreise.
- Andere Einkaufsfunktionen der bestehenden Flex-Karte (Favoriten, Gruppen, Mengen, Erledigen, Druck, Symbolsuche) bleiben unverändert.

### Einspielung nach gesondertem PR-Merge und HA-Freigabe

1. Backend v0.4.0 aus `custom_components/einkaufsliste/` nach `/config/custom_components/einkaufsliste/` aktualisieren, bisherigen Ordner vorher nach `/config/einkaufsliste-backups/` sichern; Home Assistant bei geprüfter Konfiguration neu starten.
2. Integration **Konfigurieren**: `todo_entity=todo.wocheneinkauf`, `kaufland_store_id=DE5233`. Das Parse.bot-Passwortfeld leer lassen, damit der vorhandene Schlüssel **beibehalten** wird.
3. Im Dashboard `dashboard-home-flex` die bereits vorhandene registrierte `custom:einkauf-flex-card`-Ressource auf den Inhalt von `www/einkauf-flex-card.js` aktualisieren (nach Sicherung der Ressource). **Nicht** die Einkaufslisten-, Symbol- oder Favoritenentitäten austauschen. Preis-Sensor wird bei passender `todo_entity` automatisch erkannt oder explizit als `price_sensor` gesetzt.
4. Browser hart neu laden; „Eier“ und „Wasser“ aus `todo.wocheneinkauf` müssen erscheinen. Button bei einem Artikel öffnen, Markt wählen, Suchtext ändern und einen angebotenen Artikel **ausdrücklich** zuordnen.
5. Einkaufseintrag entfernen/erneut hinzufügen, um die gespeicherte Auswahl zu verifizieren; eine Zuordnung ändern und im nächsten Tagesangebot auf abgelaufene Preise prüfen.

**Wichtig:** Diese Schritte sind noch nicht in Home Assistant durchgeführt; der Branch wird vor dem Merge und vor HA-Installation nur im privaten Projekt-Repository geprüft.


## Freie Produktsuche: Open Food Facts und Open Prices (Version 0.5.0)

**Kein Kaufland-Filialvollsortiment:** Open Food Facts liefert Community-Produktdaten mit EAN, Marke und Packungsgröße, jedoch keine Gewähr, dass sie in einer bestimmten Filiale geführt werden oder welchen Regalpreis sie haben.

Die bestehende Flex-Karte 1.10.0 erhält zwei getrennte Reiter: **Alle Produkte** (Standard, inklusive Suche und Weitere-Produkte-Paginierung) und **Angebote** (bestehende Parse.bot-Kaufland-Filialaktionen). Bei fehlendem Preis steht ausdrücklich „Preis nicht verfügbar“. Eine EAN-Wahl wird zusammen mit Produktbezeichnung, Marke, Packungsgröße und Marktpräferenz lokal pro Einkaufsnamen gespeichert. Alte Artikel- und Angebotszuordnungen bleiben kompatibel.

**Open Prices:** Nur für eine bewusst ausgewählte EAN fragt der Koordinator nach belegten, höchstens einen Tag alten deutschen EUR-Preisbeobachtungen bei der gewählten Händlerkette. Er kann **nicht** bestätigen, dass der genannte Preis in der konkret konfigurierten Kaufland-Filiale gilt. Ein Beleg erscheint als **≈ gemeldeter Preis** mit Herkunftshinweis, nicht als garantierter Regalpreis. Ergebnisse werden sechs Stunden gecacht, Preislosigkeit ist erlaubt.

**API- und Datenschutzgrenzen:** Die OFF-Volltextsuche nutzt derzeit die ältere dokumentierte /cgi/search.pl-API, da /api/v2/search nur strukturierte Filter bietet. Pro HA-Eintrag wird mindestens 7 Sekunden zwischen Fremdabfragen gewartet (maximal 10 OFF-Suchanfragen/Minute/IP laut Betreiber), Suchergebnisse werden sechs Stunden lang mit max. 50 Suchseiten gecacht, maximal 25 Seiten à 80 rohe Ergebnisse unterstützt. Suchen starten nur beim bewussten Öffnen des Produktdialogs sowie beim Klick auf Suchen / Weitere Produkte; kein Anfrageversand je Taste. Der aktuelle Suchbegriff wird an Open Food Facts übertragen, **niemals die gesamte Todo-Liste**. Open Prices erhält nur eine zuvor explizit gewählte EAN. Es entstehen keine neuen kostenpflichtigen Parse.bot-Anfragen pro Katalogsuche.

Datenherkunft: Open Food Facts und Open Prices unter Open Database License (ODbL); Aktionsangebote über Parse.bot sind separat. Anbieter- und Lizenzbedingungen beachten.

**Freigaben:** Dieser Branch ist weder automatisch gemergt noch in Home Assistant installiert. Nach separatem Merge und separater HA-Freigabe aktuelle Integration 0.4.0 und Flex-Karte 1.9.0 sichern, Backend auf 0.5.0 und Flex-Karte auf 1.10.0 aktualisieren; Home Assistant-Konfigurationscheck und Browser-Hard-Reload durchführen. Vorhandene Todo-Liste, API-Schlüssel, Favoriten, Kategorien, Mengen, Symbolauswahl und Druckfunktionen erhalten.

**Tests:** Wasser, Milch und Eier; Kategorien/Marken/Packungsgrößen, Weitere-Produkte-Seiten, EAN-Auswahl ohne Preis, Marken- und Marktwechsel, Wiederverwendung bei erneutem Hinzufügen sowie Ablauf von Preisbelegen. Die Abdeckung von Community-Daten wird nicht garantiert.


## Sichere Produktauswahl und Zurücksetzen (Integration 0.5.1, Flex 1.10.1)

Diese Nachbesserung übernimmt gezielt die zwei noch fehlenden Funktionen des älteren, durch PR #12/#13 ersetzten PR #11:

- **Identitätsbindung:** Bei der manuellen Kaufland-Aktionsauswahl speichert die Integration neben der Artikelnummer jetzt genau die bestätigte Produktbezeichnung, Menge, Einheit und Packungsbeschriftung. Wenn die Artikelnummer später für einen anderen Artikel, eine andere Menge oder Packung steht, bleibt die gespeicherte Auswahl bestehen, **aber kein Preis wird angezeigt**. Im Dialog erscheint ein Hinweis zur erneuten Bestätigung. Preisänderungen bei ansonsten identischem Produkt dürfen weiterhin als gültige aktuelle Aktion angezeigt werden.
- **Altdaten:** Bereits mit 0.4.0 gespeicherte Kaufland-Auswahlen, die noch keine vollständigen Packungsmetadaten besitzen, werden nicht gelöscht, müssen aber vor einer weiteren Preisanzeige einmal explizit erneut bestätigt werden. EAN-Produkte aus Open Food Facts/Open Prices und Nur-Markt-Präferenzen bleiben funktionsfähig.
- **Auswahl zurücksetzen:** Bei vorhandener Auswahl gibt es im bestehenden Flex-Produktdialog die Schaltfläche **Auswahl zurücksetzen**. Der Dienst `einkaufsliste.clear_product_choice` entfernt ausschließlich die Zuordnung zu diesem Einkaufsnamen aus dem jeweiligen Integrationseintrag. Die Einkaufslistenartikel, Favoriten, anderen Einkaufsprodukte und Parse.bot-Zugangsdaten bleiben unverändert. Erneutes Zurücksetzen ist idempotent.
- **Regression:** Python-Tests prüfen geänderte Produktnamen, Mengen, Einheiten und Packungsbeschriftungen, unveränderte Produkte mit neuem Aktionspreis, Legacy-Auswahlen und isoliertes Zurücksetzen. Ein Node-Test prüft das Anzeigen/Auslösen des Rücksetzbuttons samt Fehlermeldung und die bestehenden Angebots- und Produkttabs.

**Abnahme:** Nur auf dem Feature-Branch zur PR-Prüfung. Keine automatische Installation in Home Assistant, kein Merge nach main ohne separate Freigabe. Nach gesonderter Installationsfreigabe Version 0.5.0 und die bestehende Kartenressource vor dem Einspielen von 0.5.1/1.10.1 sichern.


## Direkte Installation in Home Assistant (verbindlicher Standard)

GitHub dient ausschließlich der Quellcodeverwaltung und Prüfung per Branch/PR. Die Bereitstellung in Home Assistant erfolgt **direkt über den vorhandenen Studio Code Server beziehungsweise einen autorisierten direkten Dateizugriff**, nicht über HACS oder eine GitHub-Installation in HA.

Vor jedem Rollout die tatsächlich installierten Dateien und die Konfiguration prüfen, die Integration unter `/config/custom_components/einkaufsliste/` und die bestehende Einkauf-Flex-JavaScript-Datei unter ihrem tatsächlichen Pfad in `/config/www/` sichern. Erst dann die freigegebenen Dateien gezielt ersetzen. Vorhandene Config-Entries, `todo.wocheneinkauf`, Favoriten, Produktzuordnungen und Zugangsdaten nicht überschreiben oder neu anlegen. Nach Dateiübertragung Konfiguration prüfen, erforderlichen Neustart kontrolliert durchführen, Browser-Cache neu laden und Versionen/Funktionen testen. Für 0.5.1/1.10.1 insbesondere Wasser, Milch, Eier, Angebots-/Produkttabs, Preisidentität und `clear_product_choice` prüfen. Kein Rollout ohne gesonderte Freigabe; keine Geheimnisse in GitHub ablegen.
