# Projektstatus – Einkaufsliste

**Stand:** 2026-10-24

- PR #3 und PR #4 sind nach ausdrücklicher Freigabe nach `main` übernommen.
- Auf Feature-Branch `feature/home-assistant-live-price-integration`: erste installierbare Home-Assistant-Custom-Integration mit UI-Konfiguration, `todo.get_items`-Abruf, Sensorattributen, 30-Minuten-Polling, Marktwechsel und gespeicherter Variantenwahl.
- HTTPS-Preisfeed-Adapter lädt ausschließlich explizit als verifiziert markierte Angebote; Variantenabgleich, Gültigkeitsfenster und Marktauswahl gelten.
- **Noch keine eingebauten offiziellen Händler-Liveadapter; ohne verifizierten Feed keine Preisangaben.** Filialpreise und Verfügbarkeit bleiben unbestätigt.
- GitHub-CI/HA-Praxistest werden im Pull Request geprüft. Kein Merge dieses Feature-Branches ohne neue Freigabe.
