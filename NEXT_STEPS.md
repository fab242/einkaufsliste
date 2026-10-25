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


## PR #11: Artikelauswahl pro Produkt und Markt (2026-10-25)

- [x] Fehlende Preisansicht auf falsche Todo-Entität zurückgeführt (aktive Liste `todo.wocheneinkauf`, Favoriten `todo.einkauf_favoriten`).
- [x] Neue unabhängige Flex-Preiskarte mit Button, Dialog, Suche, Händler- und Produktauswahl sowie gespeicherter Änderung vorbereitet.
- [x] Lokale Backend-Services zur Auswahl, Speicherung und zum Zurücksetzen von Einkaufsartikel-Präferenzen angelegt; nur aus dem Kaufland-Cache gültige Angebote verwenden.
- [ ] CI, JavaScript-Syntax und Regressionstests für PR #11 erfolgreich abschließen; PR überprüfen.
- [ ] Nach gesonderter Merge-Freigabe und Installationsfreigabe HA-Integration `0.4.0` installieren, alte Kartenressource als Backup belassen, zweite Integration für `todo.wocheneinkauf` einrichten.
- [ ] Karten-Dialog in HA manuell mit `Eier`, `Wasser`, freiem Suchartikel und Favoriten testen; gespeicherte Zuordnung nach erneutem Einkauf und Händlerwechsel prüfen.
- [ ] Nächste Marktadapter (dm etc.) separat planen, einschließlich valider Livepreisquelle und Filialgenauigkeit.
