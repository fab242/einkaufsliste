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


## PR #11 – Einkauf-Flex mit Markt- und Produktwahl (2026-10-25)

- Ursache für fehlende Eier/Wasser im separaten Preisvergleich bestätigt: normale Einkauf-Flex-Karte nutzt `todo.wocheneinkauf` (zwei offene Artikel); Test-Preissensor nutzt derzeit `todo.einkauf_favoriten` (null offene Artikel). Das ist eine falsche Listen-Zuordnung, kein Händlerfehler.
- Neuer Feature-Branch `feature/per-item-shop-offers-20261025`: versioniertes zusätzliches Flex-Kartenelement mit Preis-/Marktauswahl und Wiederverwendung, Backend-Services für lokale Angebotsuche und dauerhafte per-Artikel-Auswahl unabhängig vom Favoritenstatus, Offline-Tests und Dokumentation.
- Der vorhandene Live-Stand in Home Assistant bleibt zunächst `0.3.0` und die vorhandene Flex-Karte bleibt unverändert. PR #11 noch **nicht** gemergt oder installiert.
- Kaufland ist die einzige in diesem Auswahldialog mit geprüftem Filialangebot angebundene Quelle. dm/Aldi/nahkauf sind vorerst nur speicherbare Marktpräferenzen, **keine behaupteten Preise**.
