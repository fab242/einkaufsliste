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
