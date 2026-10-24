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
