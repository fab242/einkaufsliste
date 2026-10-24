# Projektstatus – Einkaufsliste

**Stand:** 2026-10-24

## Bestätigt

- PR #3 wurde nach ausdrücklicher Freigabe nach `main` gemergt (Squash-Commit `fc9b5f9a239fc64204d2e72d5533c287d462395f`).
- Neuer Feature-Branch `feature/shopping-planner-ha-foundation` mit Marktauswahl, persistenten Präferenzen, strengem Preisvergleich, Adapter für `todo.get_items`, Tests und CI-Workflow.
- GitHub-Speicherung wurde bestätigt. Automatisierte Testergebnisse und eine echte Home-Assistant-Installation sind noch nicht verifiziert.
- **Keine echten Händlerpreise, keine vollständige Home-Assistant-Integration.**

## Risiken

Händler-Angebote können nicht alle Markt-/Filialpreise abdecken. Artikelzuordnung durch externe Adapter muss auf Variante, Marke, Verpackung und Einheit geprüft werden; bloße Namen reichen nicht aus.
