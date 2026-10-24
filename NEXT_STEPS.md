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
