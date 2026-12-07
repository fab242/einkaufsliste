# Projektstatus – Einkaufsliste

**Stand:** 2026-10-24

## In main

- PR #3, #4 und #5 gemergt: Produktvarianten, Marktauswahl, gespeicherte Präferenzen, Home-Assistant-Python-Integration und verifizierter Preisfeed.
- Die Integration ist bislang nicht als installiert in der Home-Assistant-Instanz bestätigt.

## In dieser Sitzung

- Test-Dashboard **Einkaufsliste Test** in der verbundenen Home-Assistant-Instanz unter `/einkaufsliste-test/preise` gespeichert und erneut gelesen.
- Eigenständige Lovelace-Kartenressource als Inline-Modul in Home Assistant hinterlegt; kein visueller Screenshot verfügbar.
- Frontend-Preisfelder befinden sich in derselben Zeile wie die Produktnamen, mit Fallback „Preis unbekannt“.
- Feature-Branch `feature/inline-prices-and-open-prices`: Erweiterung der Python-Integration um Open-Prices-Abfrage für bestätigte EANs, EAN-Verknüpfungsservice und JS-Kartendatei.
- Test-Dashboard nutzt derzeit `todo.einkauf_favoriten`; bestehende Karten nicht geändert.
- **Nicht bestätigt:** vollständige Backendinstallation in HA, gemessene echte Händlerpreise für die ausgewählten Produkte, visuelle Browserabnahme.

## Preise

- HTTPS-Feed: geprüfte, zeitnahe Preise, soweit ein Feed angeschlossen ist.
- Open Prices: durch Community gemeldete Preisbeobachtungen (Beleg, Barcode, Standort, Händler), ausdrücklich nicht als Echtzeit-Filialpreise zu verstehen.
- Keine behauptete vollständige Abdeckung von dm/Kaufland/Aldi/Nahkauf.

## Update: Installierbarkeit und dm-MCP-Adapter (Feature-Branch)

- Branch `feature/hacs-install-and-price-verification`: HACS-Metadaten `hacs.json`, Version 0.2.0, direkter dm-MCP-Adapter nur für exakt bestätigte EANs, interaktive Produktvarianten-Auswahl und zusätzliche Tests.
- Verbundene HA-Version 2026.10.3; die Test-Einkaufsliste `todo.einkauf_favoriten` wurde lesend geprüft (18 offene Einträge). Bestehende Einträge nicht geändert.
- HACS-Registrierung von `fab242/einkaufsliste` auf dem bisherigen Stand fehlgeschlagen; Backend-Installation und Neustart **nicht durchgeführt**. Nach Merge des HACS-Metadaten-Branches erneuter Installationsversuch nötig.
- Die Test-Dashboardressource wird separat in HA verwaltet und kann unabhängig vom Backend aufgerufen werden.
- dm-MCP: Parser-/Transportcode vorhanden; realer Serveraufruf, Produkte, Preise und Filialgenauigkeit noch nicht live verifiziert. Keine Vollabdeckung von dm, Kaufland, Aldi, Nahkauf.


## Stand 2026-10-25: Home Assistant und Produktabdeckung

- Die Integration wurde in der verbundenen Home-Assistant-Instanz mit einer vorhandenen todo-Liste erfolgreich geladen; der Preisübersichtssensor liefert Artikeldaten. Ein veralteter Sensor-Eintrag kann weiterhin „unavailable“ sein.
- Noch keine bestätigten Händlerpreise aus der Live-Instanz; ohne exakt bestätigte EAN oder verifizierten HTTPS-Feed werden keine Preise geschätzt.
- Im Feature-Branch `feature/catalog-coverage-and-price-diagnostics` sind häufige Lebensmittel- und Haushaltsbegriffe durch sichere Varianten ergänzt. Die Oberfläche unterscheidet nach Installation dieser Version zwischen unbekanntem Produkt, unklarer Variante und fehlender Preisquelle.
- dm-MCP wird weiterhin nur mit bestätigten GTINs aufgerufen; Kaufland hat keinen integrierten offiziellen Filialpreisadapter. Die Kaufland-Seller-API bedient den Online-Marktplatz, nicht die Filialpreise.
- Die Codeänderungen dieses Branches sind ohne Merge und erneute Installation noch nicht live in Home Assistant.


## Kaufland Parse.bot (Feature-Branch, 2026-10-25)

- Nutzer hat Parse.bot-Angebotsabfrage für **DE5233 Erfurt T.E.C.** erfolgreich ausgeführt (711 Produktdatensätze, Aktionszeitraum mit Datumsfeldern). Keine Zugangsdaten erhalten oder nach GitHub übertragen.
- Branch `feature/kaufland-parsebot-promotions`: Parse.bot-Adapter für Filialaktionen, HA-Optionsfelder, 24h-Abfragecache, strikt datumsgebundene Angebote, nur manuell bestätigte Produkt-/Artikelnummer-Zuordnung und Kennzeichnung in bestehender Karte.
- Noch offen: CI-Abnahme, separater Merge, HA-Installation mit lokalem API-Key und Live-Test der Automatik. **Keine Aussage zu regulären Kassenpreisen.**


## Einkauf-Flex mit artikelgenauer Marktwahl – 2026-10-25

- Read-only geprüft: reale Einkaufsartikel „Eier“ und „Wasser“ liegen in `todo.wocheneinkauf` (2 offen), während der Preisübersichtssensor der bisherigen Integration `todo.einkauf_favoriten` (0 offen) liest. Dies ist die Ursache für die leere Preiskachel.
- Neue Version 0.4.0 auf Branch `feature/product-market-picker`: konfigurierbare Todo-Datenquelle, persistent gespeicherte Händler- und Artikelwahl pro normalisiertem Einkaufsnamen, servicegestützte Suche im vorhandenen Kaufland-Angebotscache, Preisgültigkeitsprüfung, versionierte bestehende Einkauf-Flex-Karte 1.9.0 mit kleinem Auswahlbutton und Dialog.
- Die originale Flex-Karte wird nur in das private Projekt-Repository übernommen; die derzeit aktive HA-Karte und vorhandene Favoriten, Mengen, Kategorien, Symbole, To-do-Elemente werden **nicht** verändert.
- Kein Merge nach main und keine HA-Installation ohne gesonderte Freigabe.


## Breiter Katalog – Planung/Umsetzung auf Branch 2026-10-25

- Branch feature/broad-product-catalog: Open-Food-Facts-Produktsuche mit Rate-Limit, Cache, Paginierung und bestätigter EAN-Auswahl neben Kaufland-Aktionsangeboten.
- Flex-Karte 1.10.0: Standardtab Alle Produkte, separater Tab Angebote. Open Prices meldet allenfalls belegte Händlerpreisbeobachtungen, keine bestätigten Filialpreise.
- Alte Favoriten, Einkaufslisten, Marktentscheidungen und Parse.bot-Angebotsverknüpfungen bleiben kompatibel.
- Branch noch nicht gemergt und nicht in Home Assistant installiert; Tests/PR-Abnahme offen.


## Sicherheitsnachbesserung zur Produktauswahl – 2026-10-25

- Fehlender Teil von PR #11 gezielt auf aktuellem main als Branch `feature/pr11-selection-safety-reset` nachgezogen; ältere PR-Änderungen nicht vollständig übernommen.
- Neue Kauf-Aktionsauswahl speichert vollständige Artikelidentität (Name, Menge, Einheit, Packungsangabe). Geänderte Artikel/Packungen sowie unvollständige ältere Auswahlen zeigen keinen Preis, bleiben aber zur erneuten Auswahl sichtbar.
- Existierende Einkauf-Flex-Karte um einen Rücksetzknopf ergänzt; Backend-Dienst entfernt ausschließlich den einzelnen gespeicherten Einkaufsnamen. EAN-Katalog und bestehender Angebotsreiter bleiben unberührt.
- Backendversion 0.5.1, Flex-Karte 1.10.1. Noch kein Merge oder HA-Rollout.


### PR-Abwicklung

- Ersatz-PR **#14** auf Branch `feature/pr11-selection-safety-reset` erstellt. Der ältere PR **#11** wurde ohne Merge als überholt geschlossen; der Kommentar verweist auf #14.
- Merge von #14 und Installation in Home Assistant stehen noch aus und benötigen eigenständige ausdrückliche Freigaben.


## Stand 2026-10-26 – HA-Deployment

- `main` enthält den gemergten PR #14 mit Backend 0.5.1 / Flex-Karte 1.10.1; Installation in HA ist **nicht bestätigt**.
- HA-Integration wurde als geladen erkannt; `todo.wocheneinkauf` ist konfiguriert. Die Flex-Karte ist im Dashboard Home Flex referenziert.
- HACS-Registrierung des privaten Repositories schlug fehl. Künftig ausschließlich direkte Installation über Studio Code Server bzw. autorisierten Dateizugriff, ohne HACS/GitHub-Installation in HA.
- Eine vorhandene automatische HA-Sicherung vom 2026-10-25 wurde nachgewiesen; die zusätzlich angestoßene Sicherung war wegen Zeitüberschreitung nicht bestätigt. Vor Installation neue Sicherung verifizieren.
- Dieser Dokumentations-PR ändert keine Home-Assistant-Dateien oder -Konfigurationen; separater Rollout ausstehend.

## Stand 2026-10-26 – Zusätzliche reguläre Preisbelege (Feature-Branch)

- Die in Home Assistant installierten Dateien wurden inzwischen **lesend** als Backend 0.5.1 und Einkauf-Flex-Karte 1.10.1 bestätigt; Kaufland-Aktionssuche und ein ausdrücklich gewählter Preis wurden im temporären Ende-zu-Ende-Test nachgewiesen.
- Im **separaten Branch `feature/regular-prices-local-receipts-20261026`** ist Backend 0.6.0 / Flex-Karte 1.11.0 in Arbeit: dm-Onlinepreis für bestätigte GTIN; nachgewiesene, nicht rabattierte Open-Prices-Belege mit Datum (bis 90 Tage); lokale Bonpreis-Historie mit manueller Eingabe und validiertem JSON-Import.
- Kaufdaten werden nur lokal im vorhandenen HA-Eintrag gespeichert, nicht im Repository. Kein automatischer PDF-/eBon-Import.
- CI-/PR-Abnahme und reale dm-MCP-/Open-Prices-/Bonpreis-Livetests müssen vor einer HA-Installation abgeschlossen werden.
- **Dieser Branch ist nicht nach main gemergt und nicht in Home Assistant installiert.** Vor Deploy Sicherung und ausdrückliche separate Freigabe erforderlich.

## Rollout 2026-10-26 – Backend 0.6.0 / Einkauf-Flex-Karte 1.11.0

- **Tatsächlich in Home Assistant installiert:** Backend **0.6.0**, Einkauf-Flex-Karte **1.11.0**. Quellstand: Merge-Commit `077d649e5aae754200ad32e6e536c2b022e2f498` (PR #16). Direkter autorisierter Dateizugriff, kein HACS.
- Geschützte HA-Konfigurationssicherung `Vor_Einkaufsliste_0_6_0_Rollout_20261026` geprüft; zusätzlich alle neun ersetzten Altdateien samt JS in `custom_components/einkaufsliste/_rollback_20261026_1045/` vor der Änderung kopiert und direkt gegengeprüft.
- Neue Python-/Service-/Metadatendateien vor und nach dem Schreiben mit dem gemergten GitHub-Inhalt verglichen. Das aktive Lovelace-Inline-Modul wurde unter seiner **bestehenden Ressourcen-ID** auf Version 1.11.0 aktualisiert und nachgelesen.
- HA-Konfigurationsprüfung vor Neustart: gültig. Neustart ausgelöst; HA danach wieder erreichbar, Preisvergleichseintrag `loaded`, **12 Dienste** registriert (vorher 8). Bestehende Einkaufslisten-/Favoriten-Datenbestand erhalten; Preisübersichtssensor arbeitet.
- Kaufland-Angebotssuche nach Neustart und neuer read-only Bonpreis-Historie-Dienst erfolgreich geprüft. Kein Parse.bot-Abruffehler.
- **Noch nicht abgenommen:** Offizielle dm-Online-Suche liefert bei mehreren generischen Suchbegriffen trotz erfolgreicher HA-Serviceantwort **keine verwertbaren Produkte**. dm-Response-Schema/Parser/Quelle read-only diagnostizieren; keine Preise erfinden. Realer Open-Prices-Normalpreis und Einfügen/Entfernen eines **echten** Bonpreises noch nicht im Livebetrieb bestätigt.
- Keine Änderungen an gespeicherten Produktzuordnungen, echten Bon-Daten oder HA-Optionen. Browser-Hard-Reload und visuelle Frontend-Abnahme bleiben offen (Screenshot-Engine nicht installiert).

## Stand 2026-10-26 – dm-MCP-Livebefund und Parserfix

- PR #17 wurde bestätigt gemergt; `main` enthielt bei Arbeitsbeginn Commit `b45d080bb005a14548eb6ee08c9d1be6a3a7f212`.
- Auf Branch `feature/dm-mcp-response-fix-20261026`: Backend-Korrektur **0.6.1** für JSON-verpackte TOON-Produkttabellen und dm-Preisformat `1,75 €`.
- Öffentlicher dm-MCP-Livetest aus isolierter GitHub Actions-Umgebung: **15 validierte Produkte**, gezielte Produkttitelsuche mit **exakter GTIN-Zuordnung und erkanntem dm-Onlinepreis 1,75 €**. Reine GTIN-Suche lieferte das Produkt nicht zuverlässig.
- Sicherheitsregel: bestätigter öffentlicher Produktname für die Abfrage, EAN exakt verifizieren, keine Zuordnung über unsichere Produktähnlichkeit, erklärenden Servertext ignorieren, keine Einkaufslisteninhalte oder Zugangsdaten übertragen.
- Bestehende Einkaufsliste / HA-Code **nicht** verändert; aktuell installierter Backendstand bleibt **0.6.0**, Flex-Karte **1.11.0**. Nach PR-Abnahme Merge und HA-Rollout nur mit jeweils gesonderter ausdrücklicher Freigabe.


## 2026-10-26 – dm-Produktsuche 0.6.2 / Flex 1.11.1 (Feature-Branch)

- Live-Ursache: "Proteinriegel" zeigte nur 15 dm-Treffer; Sportness Proteinriegel 60 % Caramel Toffee Crisp, 45 g, EAN 4066447319637, fehlte. Eine gezielte offizielle "Toffee Crisp"-Suche bestätigte EAN und 0,95 € Onlinepreis.
- Neuer Branch `feature/dm-search-refinements-20261026`: On-Demand-Suchseiten mit je einer zusätzlichen Kategorie-Abfrage, EAN-Deduplizierung, Filtern fachfremder Treffer, Relevanzsortierung und 5-Minuten-RAM-Cache. Python- und JS-Regressionstests ergänzt.
- Noch kein Merge und kein HA-Rollout. Produktive Version bleibt Backend 0.6.1 / Karte 1.11.0. Keine persönlichen Einkaufsdaten verändert.


## 2026-10-26 – dm-Tippfehler und Suchdialog 0.6.3 / Flex 1.11.2 (Feature-Branch)

- PR #19 ist bestätigt gemergt (`main`-Merge-Commit `96910880c2955dcc1a0f54a3f6e79323b1e1b88f`). Backend 0.6.2 und Flex-Karte 1.11.1 wurden direkt in Home Assistant installiert, konfiguratorisch geprüft und der Sportness-60-%-Riegel (EAN `4066447319637`) über `Proteinriegel`, Seite 2, live bestätigt; Kaufland 9 Suchtreffer, Warenliste/Favoriten erhalten.
- Verbleibende Nutzerhürde: Tippfehler `Proteinrigel` aktiviert keine Sorten-Erweiterung; die Karte öffnet häufig zuerst den OFF-Reiter und zeigt nachgeladene Treffer weit unten.
- Auf `feature/dm-search-typo-dialog-20261026` implementiert: beschränkte Vollwort-Aliasnormalisierung für manuelle dm-Suche, automatischer dm-Online-Reiter beim Öffnen/Marktwechsel, sichtbarer Nachladebutton unter dem Suchfeld, neue EAN-geprüfte Sorten oben plus Statushinweis, Backend 0.6.3 und Flex 1.11.2. Zusätzliche Python-/JS-Regressionstests.
- **Nur GitHub-Feature-Branch; kein Merge/kein HA-Deployment.** GitHub-CI-Abnahme und späterer manueller Browser-Livetest stehen noch aus. Kein Einkaufsdaten-Schreibzugriff.


## 2026-10-26 – Automatisch ergänzte dm-Proteinriegel-Erstsuche (Feature-Branch 0.6.4 / Flex 1.11.3)

- Ausgangslage vor diesem PR: PR #20 gemergt, GitHub `main` = `a8ab4b7a21f7c5c2ee2c0bcf6c418de738577d1b`; HA Backend 0.6.3 und Flex-Karte 1.11.2 bestätigt installiert. Unter `Proteinrigel` / `Proteinriegel` ergab die erste offizielle dm-Suche bis zu 15 Ergebnisse, den real bestätigten Sportness-Riegel EAN `4066447319637` aber erst unter `Toffee Crisp` beziehungsweise auf manueller Seite 2.
- Nur auf `feature/dm-proteinbars-initial-results-20261026`: Bei expliziter dm-Kategoriesuche einmalig höchstens zwei Provider-Aufrufe (normal + `Toffee Crisp`), valide zusätzliche EANs vor der normalen Liste, Deduplizierung/Marken- und Kategoriefilter. Folgeseiten überspringen bereits verwendete Suchfacette; bei einem isolierten Fehler der Erst-Ergänzung bleibt die Grundsuche verfügbar und das Nachladen ermöglicht erneuten Versuch.
- Cache: fünf Minuten, höchstens zwölf Suchbegriffe, pro Abfrage ein asynchrones Lock; gleiche kanonisierte Schreibweisen teilen den Cache. UI macht automatisch ergänzte Sorten als solche sichtbar, ohne Produkt- oder Preisauswahl.
- Backend 0.6.4, Flex-Karte 1.11.3, Tests und README auf Feature-Branch. **Kein Merge und kein HA-Rollout** ohne gesonderte Freigabe; keine Einkaufslisten-, Favoriten- oder Kaufland-Daten geändert.


## 2026-10-26 – Sicherer Kaufland-Bonimport, Stufen 1/2 (Feature-Branch)

- Auf Branch feature/kaufland-receipts-safe-import-20261026: lokales Konsolenwerkzeug für deutschen Kaufland-Text-PDF-Export. Vor JSON-Ausgabe werden Datum, Filiale/Kasse/Bonkennung, Mengen, Rabatte/Pfand/Retouren und centgenaue Summe geprüft; EAN und bezahlter Stückpreis müssen ausdrücklich bestätigt werden.
- Keine vollständigen Bons, Einkaufslisten, Zahlungsdaten oder Zugangsdaten in GitHub. Private Ausgabe mit Modus 0600; SHA-256-basierter lokaler Export-Dublettenindex. Der separate HA-Importservice existiert bereits und muss **zusätzlich manuell** ausgeführt werden; eine neue Dashboard-Uploadfunktion oder serverseitige Dublettenerkennung für diese manuelle Übergabe wurde nicht implementiert.
- Strikt deaktivierter, netzwerkfreier API-Antwortadapter mit synthetischer DE/EUR-Prüfung, keine Kaufland-Anmeldung, keine realen Transaktionsabfragen.
- Unverändert auf main/HA: Backend 0.6.4, Flex-Karte 1.11.3. **Kein Merge, kein HA-Rollout.** CI- und Integrationstests im PR prüfen.

## 2026-10-27 – Kaufland-DE Offline-Sicherheitsnachbesserung (Feature-Branch)

- PR #24 (`52aeafedc386`) enthält den Offline-DE-Parser in `main`; keine dadurch bestätigte HA-Installation.
- Neuer Branch `feature/kaufland-offline-safety-hardening-20261027`: centgenaue Bon-/Rabattabstimmung, fehlende oder unklare Summen nicht preisberechtigt, bestätigter EAN- und Packungsabgleich.
- Separater lokaler SQLite-Transaktionsspeicher erlaubt idempotente und atomare Persistenz der *eigenen* HMAC-Bonkennungen und bestätigten Preiszeilen. Ein synchroner/atomarer Import in den produktiven HA-Speicher ist nicht enthalten.
- Offline-Regressionstests für unbekannte Rabatte, Summendifferenzen, Varianten, SQLite-Neuöffnung und Rollback ergänzt; PR-/CI-Abnahme separat.
- Keine deutschen Kaufland-API-Abfragen, keine Anmeldung, keine Änderungen in Home Assistant. Neuer Branch nicht gemergt.


## 2026-10-27 – Kaufland: Home-Assistant-Store-Import (Feature-Branch)

- `feature/kaufland-ha-idempotent-offline-import-20261027`: privater, atomar schreibender HA-Store mit internem Offline-Import für synthetisch validierte DE/EUR-Bons, HMAC-Dublettenkennungen und verifizierte EAN-/Packungspreise.
- Keine Veränderung bestehender Favoriten, manueller Bonpreise, Benutzerlisten oder Produktzuordnungen; der HMAC-Schlüssel bleibt nur im späteren privaten HA-Store.
- Kein registrierter Importservice, keine Account-Daten, keine Kaufland-API-Abfrage und keine Installation in HA. Feature-Branch nicht nach `main` gemergt.
- Offline-Tests für Neustart, fehlerhafte Daten, doppelte und parallele Importe sowie Schreibfehler vorbereitet.

## 2026-10-27 – Vereinheitlichung auf Feature-Branch

- PR #27 auf main: iOS-PDF-Import mit Pending-Sensor; keine bestätigte HA-Installation.
- Neuer Feature-Branch enthält atomare Freigabe von Pending-Bonpositionen sowie bestätigte EAN-/Packungsvarianten aus PR #29; kein zweiter PDF-Eingang.
- Kandidatenversionen Backend 0.7.2/Flex 1.12.1; main-Dateien bisher 0.6.4/1.11.3.
- Persönliche HA-entry_id aus iOS-Anleitung durch Platzhalter ersetzt; keine Secrets in Git.
- Kein Merge, keine Live-Kaufland-Abfragen oder HA-Änderungen.

## 2026-10-27 – iPhone-Bon-Upload (Feature-Branch)

- PR #30 ist auf `main` (Backend 0.7.2 / Flex 1.12.1). Im laufenden HA fehlen die PDF-Dienste noch; dort ist eine ältere Version installiert.
- Branch `feature/iphone-bon-upload-20261027`: Flex-Karte 1.13.0 mit Upload-Knopf nur auf dem iPhone, Prüfdialog, Bestätigen/Verwerfen.
- Node-Vertragstests und Browserprüfung (iPhone/iPad/Android/Desktop-Emulation) bestanden; kein Test mit echtem Bon und kein Test in der echten HA-App.
- Kein Merge, keine HA-Installation.
- Nachtrag: `manifest.json` deklarierte `pypdf` nicht, obwohl der PDF-Leser es importiert; Home Assistant hätte das Paket nicht installiert. Backend 0.7.3 ergänzt `pypdf==6.21.2` (gleiche Version wie CI) samt Regressionstest.
- Vor dem HA-Rollout lief die Integration erstmals in echtem Home-Assistant-Core (Testumgebung): `vol.IsInstance` existiert in voluptuous nicht, der Einrichtungsschritt wäre abgestürzt und die gesamte Integration nicht geladen worden. Korrigiert auf `int`; neuer CI-Job `ha-core-smoke` lädt die Integration künftig in echtem HA-Core.

## 2026-10-27 – HA-Installation Backend 0.7.3 / Flex-Karte 1.13.0

- Nach ausdrücklicher Freigabe installiert: 12 Integrationsdateien (byte-genaue Größen geprüft) und Inline-Dashboard-Ressource der Flex-Karte 1.13.0 (SHA-256 identisch mit `main`).
- Sicherung: `custom_components/einkaufsliste/_rollback_20261027_v064_to_v073/` (Backend 0.6.4 + `RESTORE.md`; Karte 1.11.3 = Commit 52aeafe, unverändert unter `custom_components/einkaufsliste/www/`).
- HA neu gestartet: 18 Dienste registriert, `sensor.einkaufsliste_bon_ausstehend` vorhanden, keine Fehler im Log. Synthetischer Test-PDF-Import erfolgreich (pypdf installiert) und anschließend verworfen; keine Preise gespeichert.
- Offen: Praxistest in der HA-iPhone-App mit eigenem Bon (Frontend-Cache leeren).

## 2026-10-27 – EAN-Scan und gemerkte Zuordnung (Feature-Branch)

- Branch `feature/bon-ean-scan-remember-20261027`: Backend 0.8.0, Flex-Karte 1.14.0. Scan-Knopf je Bonposition (HA-App-Scanner), gemerkte Bon-Text→EAN-Vorschläge.
- Tests: Python (inkl. neuer Merk-Tests), Karten-Vertragstests (Scan über External Bus, UPC-A, Abbruch, Weiterleitung), HA-Core-Smoke-Test über zwei Bons, Browserprüfung. Kein Test mit dem echten App-Scanner.
- Per PR #35 nach `main` gemergt (`1eea642`); Installation siehe nächster Abschnitt.

## 2026-10-28 – HA-Installation Backend 0.8.0 / Flex-Karte 1.14.0

- Nach ausdrücklicher Freigabe installiert: `kaufland_pending_confirm.py`, `__init__.py`, `manifest.json` (byte-genaue Größen geprüft) und Inline-Dashboard-Ressource der Flex-Karte 1.14.0 (SHA-256 identisch mit `main` `1eea642`).
- Sicherung: `custom_components/einkaufsliste/_rollback_20261028_v073_to_v080/` (alte Datei + `RESTORE.md`; Vorstand Commit 3f46f6e, Karte 1.13.0).
- HA neu gestartet: 18 Dienste, `sensor.einkaufsliste_bon_ausstehend` vorhanden, keine Fehler im Log. Synthetischer Test-Import liefert `suggested_count`/`suggested_code` (neuer Code aktiv); Testbon ohne Bestätigung verworfen, keine Preise oder Zuordnungen gespeichert.
- Offen: Praxistest mit dem Barcode-Scanner der HA-iPhone-App (Frontend-Cache leeren).

## Update 2026-10-28: Preisdaten-Reset 0.9.1 (Feature-Branch)

- Branch `feature/reset-price-data-091`: neuer Dienst `einkaufsliste.reset_price_data` (Pflichtfeld `confirm: true`), atomar im privaten HA-Store.
- Löscht Bonpreise, Bon-/Import-Dubletten, offene Bons, gemerkte Bon-Text→EAN/Eintrag-Zuordnungen, Produkt-/Marktauswahl je Eintrag, Varianten-/Barcode-/Angebotsverknüpfungen und Kaufland-Paketbestätigungen. Liste, Favoriten, Marktauswahl und Konfiguration bleiben.
- **Nicht durchgeführt:** Merge, Installation, Reset in HA (jeweils gesonderte Freigabe; vorher Backup).
- Danach geplant: 0.10.0 vereinfachter Bon-Ablauf (Variante A+B: Listeneinträge mit automatischem Bon-Vorschlag, EAN automatisch/optional scannen, „alles nacheinander scannen").

## 2026-10-28 – HA-Installation Backend 0.9.1 und Preisdaten-Reset

- PR #37 (0.9.0) und PR #38 (0.9.1) nach `main` gemergt (`b0b2f11`).
- Vor der Installation HA-Backup `7781dfaa` („vor einkaufsliste 0.9.1 reset 2026-10-28“, ohne DB) erstellt und in der Liste bestätigt.
- Installiert (byte-genaue Größen geprüft): `__init__.py`, `kaufland_pending_confirm.py`, `sensor.py`, `services.yaml`, `manifest.json`, neu `price_reset.py`. HA neu gestartet; 19 Dienste inkl. `reset_price_data`, keine Fehler im Log.
- Flex-Karte bleibt bewusst **1.14.0** (1.15.0 nicht ausgerollt; der Bon-Dialog wird in 0.10.0 ersetzt).
- `reset_price_data` mit `confirm: true` ausgeführt: entfernt 1 Bonpreis, 1 Bon-Dublette, 1 gemerkte Bon-Text→EAN-Zuordnung, 1 Produktauswahl; keine offenen Bons. Danach: 0 Bonpreise, 0 Barcode-Links, keine Produktauswahl; Einkaufsliste unverändert.

## 2026-10-28 – Einfacher Bon-Ablauf 0.10.0 / Flex-Karte 1.16.0 (Feature-Branch)

- Branch `feature/bon-simple-0100`: Bon-Dialog „Was hast du gekauft?“ (Variante A+B): Einträge + Favoriten mit vorgeschlagener Bon-Zeile, EAN optional (gemerkt/Scan/Scan-Serie), ein Knopf „Preise speichern“.
- Backend: `receipt_items.py`, Dienste `receipt_suggestions`, `receipt_match_scan`, `save_receipt_items`; Coordinator zeigt Bonpreis je Eintragsname; OFF-Einzelabruf nur bei unbekannter gescannter EAN.
- **Nicht durchgeführt:** Merge, Installation (jeweils gesonderte Freigabe; vorher Backup).

## 2026-10-28 – HA-Installation Backend 0.10.0 / Flex-Karte 1.16.0

- PR #40 nach `main` gemergt (`6d9632d`). Vorher HA-Backup `b88a70ec` („vor einkaufsliste 0.10.0 2026-10-28“, ohne DB) bestätigt.
- Installiert (byte-genaue Größen geprüft): `__init__.py`, `coordinator.py`, `manifest.json`, `off_catalog.py`, `price_reset.py`, `services.yaml`, neu `receipt_items.py`.
- Flex-Karte 1.16.0 als Datei `/config/www/einkauf-flex-card-1.16.0.js` (106800 Bytes, identisch mit `main`); bestehende Dashboard-Ressource `ecc217be…` von Inline-Code auf `/local/einkauf-flex-card-1.16.0.js` umgestellt (versionierter Pfad gegen Browser-Cache).
- HA neu gestartet: 22 Dienste inkl. `receipt_suggestions`, `receipt_match_scan`, `save_receipt_items`; Sensoren aktiv, keine Fehler im Log.
- **Offen:** Praxistest mit echtem Kaufland-Bon und Scan-Serie in der HA-iOS-App (App ggf. neu laden).

## 2026-11-12 – Favoriten-Kategorien 0.11.0 / Flex-Karte 1.17.0 (Feature-Branch)

- Branch `feature/favoriten-kategorien-20261112`: Kategorien der Favoriten im Bearbeiten-Modus anpassen (umbenennen, Symbol ändern, verschieben, löschen, neu anlegen). Backend: `categories.py`, Dienste `list_categories` / `save_categories`, Speicherung im privaten Store (`categories`); Karte 1.17.0 mit Editor und Alias-Fallback.
- Tests: `test_categories.py` (14), `tests_ha` (`test_favourite_categories`, läuft in CI `ha-core-smoke`), `test_einkauf_flex_categories.cjs` (Node, manuell); bestehende Tests grün.
- **Nicht durchgeführt:** Merge, Installation in HA (jeweils gesonderte Freigabe; vorher Backup).

## 2026-11-12 – HA-Installation Backend 0.11.0 / Flex-Karte 1.17.0

- PR #43 nach `main` gemergt (`2dfd55c`). Vorher HA-Backup `3754ee7b` („vor einkaufsliste 0.11.0 2026-11-12“, ohne DB) bestätigt; HA stand vorher nachweislich auf 0.10.0 (Dateigrößen geprüft).
- Installiert (byte-genaue Größen geprüft): `__init__.py`, `services.yaml`, `manifest.json`, neu `categories.py`.
- Flex-Karte 1.17.0 als Datei `/config/www/einkauf-flex-card-1.17.0.js` (121186 Bytes, identisch mit `main`); Dashboard-Ressource `ecc217be…` von `/local/einkauf-flex-card-1.16.0.js` auf `/local/einkauf-flex-card-1.17.0.js` umgestellt.
- HA neu gestartet: Sensoren aktiv, keine Fehler im Systemlog; `list_categories` liefert die 8 Standardkategorien (`custom: false`, noch nichts gespeichert).
- **Offen:** Praxistest des Kategorien-Editors in der HA-App (App ggf. neu laden).

## 2026-11-12 – Flex-Karte 1.17.1 (PR #45, gemergt `2eeead3`)

- Rückmeldung: Ein Tipp auf eine Kategorie öffnete im Bearbeiten-Modus sofort den Kategorie-Editor. Jetzt öffnet ein Tipp immer nur die Favoriten der Kategorie; der Editor startet nur über den Knopf „Kategorie bearbeiten“ (Stift) in der geöffneten Kategorie, sichtbar nur im Bearbeiten-Modus. Backend bleibt 0.11.0.
- Tests: `test_einkauf_flex_categories.cjs` um Fall 12 erweitert; alle Node-Tests und 169 unittest grün; CI grün.
- Installiert in HA (12.11.2026): Datei `/config/www/einkauf-flex-card-1.17.1.js` (121625 Bytes, gleich groß wie `main`); Dashboard-Ressource `ecc217be…` von `/local/einkauf-flex-card-1.17.0.js` auf `/local/einkauf-flex-card-1.17.1.js` umgestellt; kein Neustart nötig, Backend unverändert 0.11.0.
- Sicherung: benanntes Backup kam nicht zustande (blieb hängen); stattdessen automatisches Backup `5070c920` (12.11.2026, 06:34, mit DB). Rückweg: Ressource auf 1.17.0 zurückstellen (Datei liegt weiter in `/config/www`).
- **Offen:** Praxistest in der HA-App (Frontend ggf. neu laden).

## 2026-11-12 – Archiv gedruckter Listen 0.12.0 / Flex-Karte 1.18.0 (Feature-Branch `feature/archiv-20261112`)

- Drucken in der Flex-Karte archiviert die gedruckten offenen Artikel (Reihenfolge: Druck → Archiv speichern → von der Liste entfernen), höchstens 10 Listen, älteste fällt weg. Archivbereich in der Karte mit „Wieder auf die Liste“.
- Backend: neues Modul `archive.py`, Dienste `list_archive` / `archive_list`, Store-Schlüssel `archive`; Manifest 0.12.0.
- Tests: `test_archive.py` (7), `tests_ha::test_print_archive` (CI `ha-core-smoke`), `test_einkauf_flex_archive.cjs` (9 Fälle); Node-Tests für Kategorien und Archiv jetzt auch in CI; alle bestehenden Tests grün.
- **Nicht durchgeführt:** Merge, Installation in HA (jeweils gesonderte Freigabe; vorher Backup, Neustart nötig).

## 2026-12-06 – Druckskript: Drucker nur bei Bedarf eingeschaltet (HA-Skript, nicht im Repo)

- HA-Skript `script.einkaufszettel_drucken` geändert (Konfigurations-Hash `cae4ef6f55493e5a`, vorher `b53e1bd0611b1088`). Die Steckdose `switch.kuche_stecker_einkauf_drucker` ist im Normalbetrieb aus.
- Ablauf: Steckdose einschalten, bis zu 60 s auf `binary_sensor.esc_pos_printer_tm_t88iii_192_168_0_233_9100_online` warten, bei Erfolg drucken und Steckdose nach 20 s wieder aus. Ist der Drucker nicht online, schaltet das Skript die Steckdose wieder aus (nur wenn es sie selbst eingeschaltet hat) und bricht mit Fehler ab, ohne zu drucken.
- Praxistest: Erfolgsfall bestätigt. Der Abbruchfall (Drucker nicht online) ist noch nicht live getestet.
- Die Flex-Karte ist unverändert. Die Archivierung läuft nur nach erfolgreichem Druckaufruf; bei Abbruch des Skripts wird nichts archiviert (Karte meldet „Drucken fehlgeschlagen“).
- Hinweis: Die alte Konfiguration ist nicht gesichert. Rückweg: die zwei neuen Schritte entfernen und die feste 25-s-Wartezeit wieder einsetzen.
