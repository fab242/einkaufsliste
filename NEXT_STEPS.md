# Nächste Schritte – Einkaufsliste

- [x] Getrennte HA-Testansicht anlegen und Lovelace-Kartenressource direkt bereitstellen.
- [x] Preis pro Eintrag in derselben Zeile anzeigen; bei fehlenden Daten keinen Fantasiepreis anzeigen.
- [x] Öffentliche Open-Prices-Abfrage für explizit zugeordnete EAN-Varianten implementieren.
- [ ] PR dieses Branches prüfen, CI testen; Merge nach main nur nach gesonderter Freigabe.
- [ ] Aktuelle Backend-Version nach Merge in Home Assistant installieren, Einrichtungseintrag anlegen, Sensor prüfen.
- [ ] Browseransicht und Checkbox-Funktion praktisch abnehmen (Screenshot-Funktion derzeit deaktiviert).
- [ ] Offizielle dm-MCP-Produktsuche und -Preise integrieren (Tool-Schema und produktgenaue Variantenprüfung erforderlich).
- [ ] Für Kaufland, Aldi und Nahkauf verlässliche Filialpreisquellen suchen oder Datenverfügbarkeit als unvollständig kennzeichnen.
- [ ] Größeren Produktkatalog mit EAN-Mapping, Marke, Menge und Varianten ausbauen; Preisdatenqualität verbessern.

## Folgeschritte nach diesem PR

- [ ] CI-Ergebnis und Code prüfen; PR nur nach gesonderter ausdrücklicher Freigabe nach `main` mergen.
- [ ] Danach HACS-Repositoryregistrierung erneut versuchen; private Repositoryberechtigungen prüfen.
- [ ] Integrationsdateien installieren, Home Assistant kontrolliert neu starten und den Konfigurationsdialog öffnen.
- [ ] Tatsächlichen dm-MCP-Antworttyp und amtliche Onlinepreise anhand bestätigter EAN prüfen; Anpassung bei nicht unterstützt strukturierten Antworten erforderlich.
- [ ] Konkrete Barcodes und Produktvarianten für die persönlichen Einkaufsartikel ausdrücklich auswählen.
- [ ] Lieferbare Preisfeeds/Filialabdeckung bei Kaufland, Aldi und Nahkauf feststellen; fehlende Werte weiter als unbekannt anzeigen.
- [ ] HA-Dashboard mit Browser visuell testen, da Screenshot-Funktion des Connectors nicht aktiviert ist.

## Korrektur der Einkaufslisten-Auswahl

- [x] Konfigurationsdialog bietet ausschließlich vorhandene `todo`-Entitäten an und prüft deren Existenz.
- [x] Coordinator meldet fehlende Einkaufsliste verständlich, bevor `todo.get_items` aufgerufen wird.
- [ ] PR prüfen und nach gesonderter Merge-Freigabe integrieren.
- [ ] Aktualisierte Version in Home Assistant installieren und den bisherigen fehlerhaften Eintrag mit einer gültigen Liste neu einrichten (z. B. `todo.einkauf_favoriten`).


## Produktzuordnung und Preisdiagnose (2026-10-25)

- [x] Gängige Einkaufsbegriffe mit kontrollierten Produktvarianten erweitern.
- [x] Fehlende Zuordnung, Variantenwahl und fehlende Preisquelle in Sensor und Karten-Code unterscheiden.
- [x] dm-MCP-Antwortzuordnung absichern (Fehlerantworten und SSE-Request-IDs).
- [x] Kaufland-Seller-API als Quelle für Filialpreise ausgeschlossen (Online-Marktplatz).
- [ ] Pull Request und CI prüfen; Merge ausschließlich nach gesonderter Freigabe.
- [ ] Nach Merge neue Python- und JS-Kartenversion in Home Assistant bereitstellen.
- [ ] Konkrete Barcode/EAN einer dm-Variante ausdrücklich bestätigen und Live-Preisabruf prüfen.
- [ ] Für Kaufland eine autorisierte, nachprüfbare Filialpreisquelle oder einen verifizierten HTTPS-Feed finden.
- [ ] Veraltete, nicht mehr verfügbare Sensorentität nur nach gesonderter Freigabe im HA-Entitätsregister bereinigen.


## Kaufland Erfurt T.E.C. (Feature-Branch 2026-10-25)

- [x] Parse.bot Filiale `DE5233` anhand gespeicherter API-Antwort identifiziert und 711 Aktionspositionen nachgewiesen.
- [x] Read-only Parser mit Gültigkeits- und Mengenkontrolle, HA-Options-Key, sparsamen Abrufen, bestätigten Produktzuordnungen und Integration in bestehende Preiskarte vorbereitet.
- [ ] PR und CI abschließend überprüfen; Merge nur nach separater expliziter Freigabe.
- [ ] Nach Merge aktualisierte HA-Integration und Kachel installieren (separate Freigabe), vorhandene `todo.einkauf_favoriten` erhalten.
- [ ] Persönlichen Key nur lokal in HA-Optionen setzen, `DE5233` kontrollieren, Live-Preise und Produktvariantenzuordnung in HA testen.
- [ ] Nutzungsbedingungen, API-Kontingente und mögliche laufende Kosten beurteilen; eventuelle zusätzliche reguläre Preisquelle getrennt erschließen.


## Integration Preis- und Marktauswahl (2026-10-25)

- [x] Ursache leerer Preisübersicht gefunden: `todo.einkauf_favoriten` statt `todo.wocheneinkauf`.
- [x] Branch mit wiederverwendbarer lokaler Artikel-/Marktpräferenz, Kaufland-Cache-Suche, freier Namenszuordnung und vorhandener Flex-Karte 1.9.0.
- [ ] CI (Python + Node) prüfen, Fehler beheben, PR zur Abnahme bereitstellen.
- [ ] Merge nach `main` nur nach separater ausdrücklicher Freigabe.
- [ ] Nach Merge und separater HA-Freigabe Backend 0.4.0 + Einkauf-Flex-Karte 1.9.0 installieren; `todo_entity` auf `todo.wocheneinkauf` umstellen; bestehende HA-Favoriten und API-Schlüssel erhalten.
- [ ] Eier/Wasser live testen, manuelle Auswahl/Änderung, Wiederverwendung beim erneuten Hinzufügen, Filialangebote und Ablauf prüfen.
- [ ] Später dm und weitere Märkte mit eigenen verifizierten Anbietern integrieren, ohne Fantasiepreise und ohne globale Quellenverwechslungen.


## Produktsuche jenseits von Angeboten (2026-10-25)

- [x] Backend 0.5.0 / Flex-Karte 1.10.0: Open-Food-Facts-Katalogsuche, Marke, EAN, Packung und weitere Seiten; Aktionsreiter unverändert.
- [x] Sicher gespeicherte EAN/Marktpräferenz und optionale Open-Prices-Belege ohne erfundene reguläre Filialpreise.
- [ ] CI-Python-Tests und Node-Syntaxprüfung abnehmen; PR reviewen.
- [ ] Merge nach main nur nach separater ausdrücklicher Freigabe.
- [ ] HA-Rollout erst nach separater Freigabe mit Backup der bisherigen Installation und Browser-Hard-Reload.
- [ ] Wasser, Milch, Eier, weitere Seiten, gespeicherte Auswahl, gemeldete Preisbelege und UI in echter HA-Instanz testen.


## Sicherheitsnachbesserung und Alt-PR #11 (2026-10-25)

- [x] Identitätsprüfung für Produktname/Menge/Einheit/Packung; kein Preis bei geänderter Artikelnummernverwendung oder unvollständiger Legacy-Auswahl.
- [x] Separaten `clear_product_choice`-Dienst und Button mit Fehleranzeige und isoliertem Löschen hinzufügen.
- [x] Regressionstests für Python und Node vorbereiten; CI des bestehenden Workflows um Node-Test erweitern.
- [ ] GitHub Actions des neuen Feature-Branches und PR prüfen.
- [ ] PR #11 nach Anlage des Ersatz-PR als überholt kennzeichnen und schließen (nicht mergen).
- [ ] Neuen PR nach gesonderter ausdrücklicher Freigabe mergen.
- [ ] HA-Version 0.5.1 / Karte 1.10.1 nach separater Installationsfreigabe einspielen; Legacy-Auswahlen bei Bedarf neu bestätigen und UI live testen.


- [x] Ersatz-PR **#14** auf Grundlage des aktuellen `main` erstellt; der alte konflikthafte PR **#11** wurde mit Erklärung geschlossen, **nicht gemergt**.
- [ ] Vor einem Merge von #14 aktuelle CI-Ergebnisse und PR-Code noch einmal prüfen; nur nach gesonderter Freigabe mergen.


## Direkte HA-Installation – verbindlicher Weg (2026-10-26)

- [x] Festlegen: GitHub nur für Entwicklung/PR; keine Installation via HACS oder GitHub in HA.
- [ ] Vorhandene Dateien und Versionsstände in HA direkt ermitteln, einschließlich tatsächlichem Pfad der Flex-Karte.
- [ ] Vor Rollout aktuelle Integrationsdateien, JS-Ressource und relevante Konfiguration sichern; Sicherungserfolg bestätigen.
- [ ] Nach gesonderter HA-Freigabe Integration 0.5.1 und Flex-Karte 1.10.1 direkt über Studio Code Server/autorisierten Dateizugriff einspielen.
- [ ] Konfiguration, Neustart, Browser-Hard-Reload und Live-Regression (Wasser, Milch, Eier, Favoriten, Auswahl, Preise, Zurücksetzen) prüfen.

Hinweis: Frühere offene Installationsaufgaben sind als historische Planungsstände zu lesen; dieser direkte Installationsweg ersetzt sie. Der Merge von PR #14 in `main` ist bereits erfolgt. Die HA-Installation ist noch nicht bestätigt.

## dm + Normalpreise + eigene Bonhistorie (0.6.0 / Flex 1.11.0)

- [x] dm-MCP-Suche nach exakter GTIN prüfen; Onlinepreise nur aus verifiziertem offiziellen dm-Ergebnis für explizit ausgewählte Produkte berücksichtigen.
- [x] Nicht rabattierte Open-Prices-Belege mit belegtem Händler, Datum und maximal 90 Tagen als historische Preisbeobachtung kenntlich machen.
- [x] Privates Bonpreisarchiv über Home-Assistant-Store; Einzelpreis, JSON-Import, EAN-Filter und einzelne Löschung; kein Rohbon/kein automatischer PDF-Import.
- [x] Flex-Karte um dm-Online-Reiter, historische Preiskennzeichnung und Bonpreis-Eingabe erweitern.
- [ ] CI (Python, Node, Frontend-Regression) vollständig grün prüfen und PR reviewen.
- [ ] Merge nach main nur nach **neuer ausdrücklicher Merge-Freigabe**.
- [ ] Vor HA-Rollout aktuelles Backup und Ist-Version verifizieren, anschließend ausschließlich nach separater ausdrücklicher HA-Freigabe direkt installieren und Neustart/Hard-Reload ausführen.
- [ ] Live-Tests: dm-MCP-Produktantwort und tatsächlicher Onlinepreis per EAN; Open-Prices-Normalpreis mit belegtem Datum; eigenen Testbonpreis hinzufügen, anzeigen, korrigieren und rückstandsfrei löschen; alte Artikel/Favoriten/Einstellungen unverändert.
- [ ] Bei Bedarf sicheren lokalen Import digitaler eBon-PDFs als **separat zu genehmigende** Folgestufe planen; keine personenbezogenen Rohdateien in GitHub oder öffentliche Dienste übertragen.

## Nach HA-Rollout 0.6.0 / Flex 1.11.0 – 2026-10-26

- [x] Freigegebenen Merge-Commit von PR #16 direkt nach HA übertragen und Altdateien separat sichern; Lovelace-Inline-Ressource ersetzen.
- [x] HA-Konfigurationsprüfung, kontrollierten Neustart, Integration geladen, alle 12 Dienste und erhaltene Einkaufsdaten prüfen.
- [x] Kaufland-Cache-Suche und Bonpreis-Historie-Lesedienst im laufenden System prüfen.
- [ ] **Fehleranalyse dm-MCP:** generische Suchbegriffe ergeben nach Rollout 0 verwertbare Treffer. Aktuelles Tool-Schema und JSON-Antwortstruktur auswerten; nur nach **neuer Änderungsfreigabe** Code korrigieren (eigener Branch/PR) und separat erneut nach HA ausrollen.
- [ ] Mit **tatsächlich belegter** EAN und Bonpreis einen manuellen Test durchführen: Preis speichern, historisch gekennzeichnet auslesen und Eintrag anhand der ID löschen; keine Fantasiepreise anlegen.
- [ ] Open-Prices-Normalpreisquelle mit einer echten, passenden deutschen Händlerbeobachtung inklusive Rabattflag und Kaufdatum live validieren.
- [ ] Browser-Hard-Reload und Sichtprüfung der Flex-Karte auf Desktop/Mobil; ggf. Screenshot-Werkzeug nach gesonderter Freigabe bereitstellen.
- [ ] Keine weiteren Installationen oder Änderungen an HA ohne neue Freigabe; kein HACS.

## dm-MCP-Fix 0.6.1 – Abnahme und Rollout

- [x] Tatsächliches offizielles MCP-Format durch isolierte öffentliche Live-Protokollprobe ermitteln.
- [x] Produktlisten aus JSON-kodiertem TOON-Datenbereich verarbeiten, deutsche Europreise und dm-HTTPS-Links prüfen; Server-Nachspann ignorieren.
- [x] Für dm gezielt nach bestätigt katalogisiertem Produktnamen/Marke suchen und zurückgelieferte EAN strikt abgleichen.
- [ ] Python-Unittests, Home-Assistant-CI und JS-Regression auf finalem Branchstand vollständig prüfen.
- [ ] Änderungen als separaten PR gegen aktuelles `main` abnehmen; **kein Merge ohne gesonderte explizite Freigabe**.
- [ ] Nach expliziter HA-Rolloutfreigabe: bestehende 0.6.0-Dateien sichern, nur freigegebene 0.6.1-Dateien direkt installieren, Konfiguration prüfen, kontrolliert neu starten, echte dm-Suche und alten Kaufland-Weg regressieren. Keine HACS-Installation.
- [ ] Bisherige Preisdaten, Listen-/Favoritenanzahlen, Eingaben und Key unverändert verifizieren; dm-Onlinepreis als solchen kennzeichnen.


## dm-Sortensuche 0.6.2 / Flex 1.11.1

- [x] Ursache der unvollständigen generischen "Proteinriegel"-Treffer und konkrete EAN 4066447319637 öffentlich verifiziert.
- [x] Manuelle Sucherweiterung für weitere Proteinriegel-Sorten mit EAN-Deduplizierung, Filterung, Relevanzsortierung und 5-Minuten-Cache implementiert.
- [ ] GitHub Actions (Python, HA-Integration, JS) für den neuen Pull Request überprüfen.
- [ ] PR-Review und Merge nach `main` nur nach erneuter ausdrücklicher Freigabe.
- [ ] Vor HA-Rollout erneut Versionen/Dateien kontrollieren, Sicherungen anfertigen und separate HA-Installationsfreigabe einholen.
- [ ] Nach HA-Rollout "Proteinriegel" → "Weitere dm-Sorten suchen" → EAN 4066447319637 sowie Kaufland und Einkaufsdaten praktisch testen.
- [ ] Wenn der dm MCP künftig echte Pagination anbietet, die manuelle Facettenstrategie ersetzen; keine aktuelle Vollständigkeitsgarantie.


## dm-Tippvariante / Suchdialog – 0.6.3 / Flex 1.11.2

- [x] Ursache anhand `main` geprüft: zusätzliche Facetten ausschließlich für korrekt geschriebenes `Proteinriegel`; dm-Marktauswahl startet bisher teils im OFF-Katalog; neue Treffer erscheinen am Ende.
- [x] `Proteinrigel` nur als eigenständiges Wort kanonisieren; vorhandene begrenzte dm-Facetten und Kurzzeitcache ohne zusätzliche automatische Aufrufe nutzen.
- [x] Bei dm-Marktauswahl automatisch `dm Online` aktivieren; Nachladen unter Suchfeld sichtbar machen, neue Treffer oben anzeigen und statusgemäß ankündigen.
- [x] Regressionstests für beide Schreibweisen, exakte EAN, Cache, Dialog/Marktwechsel und bestehende Katalog-/Bonfunktionen ergänzen.
- [ ] Python-Tests, Home-Assistant-Validierung und JavaScript-CI für den neuen PR erfolgreich prüfen.
- [ ] Code-Review und **Merge nur mit separater ausdrücklicher Freigabe**.
- [ ] **Kein HA-Rollout ohne separate ausdrückliche Freigabe**. Bei Rollout Dateien und Inline-Kartenressource vorher sichern, Konfiguration prüfen, kontrolliert neu starten.
- [ ] Danach in echter Browseransicht beide Suchvarianten und den dm-Dialog testen; Kaufland, Warenliste, Favoriten, Preisquellen/EAN und manuelle Auswahl regressieren.


## dm-Proteinriegel auf der ersten Suchergebnisseite (0.6.4 / Flex 1.11.3)

- [x] Ursache der späten Sortentreffer bestätigt: bislang generische dm-Erstsuche mit maximal 15 semantischen Treffern und separatem `Toffee Crisp`-Aufruf erst nach Klick.
- [x] Erstsuche für beide Schreibweisen `Proteinriegel` / `Proteinrigel` um **höchstens einen** offiziellen Sorten-Suchaufruf ergänzen, Ergebnisse nach EAN/Kategorie/Marke bereinigen, neue Sorte zuerst anzeigen, keine automatisch bestätigten Preise.
- [x] Optionen für weiteren Suchklick so verschieben, dass `Toffee Crisp` nach erfolgreicher Erstsuche nicht erneut abgefragt wird; bei Fehler nur der optionalen Ergänzung normale Ergebnisse bewahren und spätere manuelle Wiederholung ermöglichen.
- [x] Per-Query-Kurzzeitcache und parallele Aufruf-Sperre, unveränderte Nicht-Proteinriegel-Suche und strenge URL/EAN/Preisprüfung berücksichtigen.
- [x] Python-/JS-Regressionstests für realen Sportness-60-%-Riegel, beiden Schreibweisen, EAN-Deduplizierung, Cache, Rate-Limit und Fallback ergänzen.
- [ ] Für den neuen Pull Request Python-Tests und Home-Assistant-Validierung in GitHub Actions kontrollieren.
- [ ] **Merge nur mit erneuter ausdrücklicher Freigabe**.
- [ ] **HA-Deployment nur mit eigener ausdrücklicher Freigabe**, Sicherung der betroffenen Dateien/Ressource, Konfigurationsprüfung und kontrolliertem Neustart.
- [ ] Nach späterem HA-Rollout praktische UI-Erstsuche am Endgerät testen; EAN `4066447319637` direkt in den ersten Ergebnissen, Onlinepreis klar gekennzeichnet, Kaufland, Einkaufsliste und Favoriten unverändert.


## Kaufland-Kassenbons sicher importieren

- [x] Lokalen Parser deutscher, textbasierter Kaufland-PDFs mit strengen Größenlimits und centgenauer Bon-Abstimmung auf Feature-Branch erstellen.
- [x] Manuelle EAN- und tatsächlich-bezahlter-Preis-Bestätigung, Konsolen-Vorschau, explizites Export-Bestätigungswort und privaten lokalen Export-Dublettenindex ergänzen.
- [x] Netzwerklosen, standardmäßig gesperrten Adapter für synthetische API-Transaktionsantworten hinzufügen.
- [x] Regressionstests und Dokumentation zu Grenzen und Datenschutz auf Branch anlegen.
- [ ] PR und CI abnehmen. Merge nach main nur mit gesonderter ausdrücklicher Freigabe.
- [ ] Optional später eigener HA-Dashboard-PDF-Upload und serverseitige Import-Dublettenprüfung auf Basis eines neu freizugebenden Plans (aktuell erfolgt JSON-Import ausdrücklich manuell).
- [ ] Vor echtem Import einen anonymisierten deutschen Kaufland-Text-PDF-Bon lokal gegen den Parser testen; Bonlayouts abweichender Versionen scheitern absichtlich.
- [ ] Separater HA-Rollout nur nach ausdrücklicher Freigabe und Backup.
- [ ] Live-Kaufland-API und Kontoanmeldung bleiben aus, bis DE-Card-XTRA-Kompatibilität, sicherer Login und Nutzungsrecht geklärt sind; dafür eigene Freigabe.


## Kaufland HA Offline-Import (27.10.2026)

- [x] Parser und sicheren, idempotenten Import in denselben privaten HA-Store als Feature-Branch implementieren.
- [x] HMAC-Bonkennungen und Preiszeilen in einem Store-Schreibvorgang speichern; keine getrennten Ledger-Commits.
- [ ] CI-Ergebnisse und PR prüfen; Merge nach `main` ausschließlich nach eigenständiger ausdrücklicher Freigabe.
- [ ] Vor einem zukünftigen HA-Rollout aktuelle Installation sichern und separat freigeben.
- [ ] Exakte Packungsbestätigung und Aufrufer-/Berechtigungsprüfung für einen späteren Importservice separat planen.
- [ ] Offizielle deutsche Card-XTRA-API-/Authentifizierungsfreigabe abklären; keine privaten API-Aufrufe vor Bestätigung.

## Kaufland-Bonimport zusammenführen – 27.10.2026

- [x] Bereits gemergten iOS-PDF-Import als einzigen PDF-Eingang erhalten.
- [x] Explizite EAN-/Preisbestätigung für ausstehende Bonpositionen mit privater atomarer Bon-/Fingerprintpersistenz ergänzen.
- [x] Einmalige EAN-/Packungsbestätigung samt Widerruf aus PR #29 übernehmen, ohne PR #29 zu mergen.
- [x] iOS-Config-ID redigieren, Backend/Flex-Kandidatenversionen auf 0.7.2/1.12.1 vereinheitlichen.
- [ ] PR- und CI-Review; Merge nach main nur mit eigener Freigabe.
- [ ] Sicheren Bedienkomfort für iOS-Pending-Bestätigung verbessern; derzeit HA-Aktionsdienst mit JSON-Bestätigung.
- [ ] HA-Rollout und Tests mit eigenen Bons nur nach separater Zustimmung.
- [ ] Berechtigten deutschen Card-XTRA-API-Abruf separat klären.

## iPhone-Bon-Upload – 27.10.2026

- [x] Upload-Knopf nur auf dem iPhone in der Flex-Karte, Prüfdialog mit EAN-Eingabe, Bestätigen/Verwerfen.
- [x] Komfort für die Pending-Bestätigung (bisher nur JSON-Aktionsdienst) über die Karte gelöst.
- [ ] PR-/CI-Review; Merge nach `main` nur mit eigener Freigabe.
- [ ] Backend 0.7.2 + Flex 1.13.0 in HA installieren (separate Freigabe), Karten-Cache in der App leeren.
- [ ] Praxistest in der HA-iPhone-App mit eigenem Text-PDF-Bon.

## Preisdaten-Reset und vereinfachter Bon-Ablauf (2026-10-28)

- [ ] PR 0.9.1 (`reset_price_data`) prüfen; Merge nur nach gesonderter Freigabe.
- [ ] HA-Backup, 0.9.1 installieren, `reset_price_data` mit `confirm: true` aufrufen (gesonderte Freigabe).
- [ ] 0.10.0: Bon-Dialog „Was hast du gekauft?" – Listeneinträge mit vorgeschlagener Bon-Zeile/Preis, EAN automatisch (gemerkt/hinterlegt) oder per Scan, Modus „alles nacheinander scannen", ein Knopf „Preise speichern".
- [ ] PR 0.10.0 / Karte 1.16.0 prüfen; Merge nur nach gesonderter Freigabe.
- [ ] Danach: Backup, Backend 0.10.0 + Karte 1.16.0 installieren, Praxistest mit echtem Bon und Scan-Serie in der HA-App (gesonderte Freigabe).

## Favoriten-Kategorien (2026-11-12)

- [x] PR #43 (0.11.0 / Karte 1.17.0) geprüft und nach `main` gemergt.
- [x] HA-Backup `3754ee7b`, Backend 0.11.0 + Karte 1.17.0 installiert (12.11.2026).
- [ ] Praxistest in der HA-App: Kategorie anlegen, umbenennen, verschieben, löschen.

## Flex-Karte 1.17.1 (2026-11-12)

- [x] PR #45 (Karte 1.17.1) geprüft und nach `main` gemergt.
- [x] Karte 1.17.1 in HA installiert und Ressource umgestellt (12.11.2026; Sicherung: automatisches Backup `5070c920`).
- [ ] Praxistest in der HA-App: Tipp auf Kategorie öffnet nur Favoriten; Editor nur über „Kategorie bearbeiten“.

## Archiv gedruckter Listen (2026-11-12)

- [ ] PR 0.12.0 / Karte 1.18.0 prüfen; Merge nur nach gesonderter Freigabe.
- [ ] Danach: HA-Backup, Backend 0.12.0 (`archive.py`, `__init__.py`, `services.yaml`, `manifest.json`) + Karte `einkauf-flex-card-1.18.0.js` installieren, Ressource umstellen, HA neu starten (gesonderte Freigabe).
- [ ] Praxistest: drucken → Liste leer, Archiv zeigt Datum; „Wieder auf die Liste“; Bon-Zuordnung nach dem Druck.
