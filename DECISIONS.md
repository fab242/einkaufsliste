# Projektentscheidungen – Einkaufsliste

| Datum | Entscheidung | Begründung |
| --- | --- | --- |
| 2026-10-24 | Projektspezifische Informationen in `fab242/einkaufsliste` verwalten | Zentral-Repository enthält nur Verwaltung |
| 2026-10-24 | Code über Branch und PR; Merge nur mit gesonderter Freigabe | Nachvollziehbarkeit |
| 2026-10-24 | Produktvarianten mit eindeutigen IDs und exakten Aliasen | Frischfleisch, Aufschnitt etc. nicht verwechseln |
| 2026-10-24 | Mehrdeutige/unbekannte Namen nicht automatisch raten | Keine falschen Preise |
| 2026-10-24 | Home Assistant liest bestehende todo-Liste; keine Schreibänderung der Einkaufsliste | Bestandsschutz |
| 2026-10-24 | Externe Preise nur aus explizit verifiziertem Feed mit Quelle und Zeitstempel; keine unbestätigten Händler-APIs simulieren | Verlässlichkeit und Datenschutz |


- 2026-10-24: Exakte GTIN statt unsicherer Textähnlichkeit als Voraussetzung für direkte dm-MCP-Preise; bei unbekannten MCP-Formaten keine Preisannahmen.
- 2026-10-24: HACS-Paketmetadaten im privaten Zielrepository; keine GitHub-Freigabe oder Merge ohne separate Genehmigung. Test-Dashboard bleibt getrennt.


- 2026-10-25: Gängige Einkaufsbegriffe bleiben mehrdeutig, wenn Sorte, Packungsgröße oder Produktart abweichen. Katalogerkennung allein begründet keinen Händlerpreis.
- 2026-10-25: dm-Onlinepreise bleiben an exakt bestätigte GTINs gebunden; die Kaufland-Seller-API wird nicht als Filialpreisquelle verwendet. Fehlende Quellen werden sichtbar ausgewiesen.


- 2026-10-25: Parse.bot `GET get_offers_by_store` als Drittanbieterquelle für **Aktionsangebote** von `DE5233` anbinden. Der persönliche API-Schlüssel bleibt ausschließlich in Home Assistant; keine sensiblen Daten in GitHub, Logs oder Sensoren.
- 2026-10-25: Angebote nur mit gültigem Datum, Preis und messbarer Menge; Verknüpfung ausschließlich nach manueller Auswahl einer konkreten Kaufland-`kl_nr` zu einer internen Produktvariante. Kein automatischer Händler-Textabgleich als Preisnachweis.
- 2026-10-25: Erfolgreiche API-Aufrufe während der HA-Laufzeit 24h cachen, Fehlversuche frühestens stündlich wiederholen; Neustart kann weitere API-Kosten verursachen. Bestehende To-do-Checkboxen unverändert lassen.


- 2026-10-25: Die Produktpreisauswahl wird in die bestehende Einkauf-Flex-Bedienung integriert, ohne die ursprüngliche Karte zu überschreiben: neues benanntes Element `einkauf-flex-price-card` als sichere Upgrade- und Rückfalloption.
- 2026-10-25: **Aktive** Einkaufslisten-Entität ist `todo.wocheneinkauf`, Favoriten-Entität `todo.einkauf_favoriten`. Der Backend-Preisvergleich muss dieselbe aktive Liste lesen, damit alle Einkaufswege (Favoriten und freie Suche) erscheinen.
- 2026-10-25: Die explizite Markt-/Artikelentscheidung wird nach normalisiertem Einkaufsnamen lokal in HA gespeichert. Ändert sich ein Artikelname, die Packung oder seine Gültigkeit, bleibt die Entscheidung ohne Preis bestehen statt auf eine möglicherweise falsche Alternative zu wechseln.
- 2026-10-25: Jeder Händler bekommt später eine eigene geprüfte Suchquelle. Bis dahin können dm/Aldi/nahkauf zwar gewählt, aber nicht mit erfundenen Preisen bestückt werden. Kaufland-Dialogsuche verursacht keine zusätzlichen kostenpflichtigen Parse.bot-Aufrufe.
