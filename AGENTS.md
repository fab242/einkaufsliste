# Agentenregeln für Einkaufsliste

**Ziel-Repository:** `fab242/einkaufsliste` (privat, Hauptbranch `main`).

Dieses Repository enthält projektspezifische Informationen und künftigen Projektcode. Zentrale Zuordnungen und gemeinsame KI-Regeln liegen in `fab242/ai-project-sync`.

1. Bestimme vor jeder Arbeit das eindeutige Ziel-Repository. Lies die relevante `README.md` sowie `PROJECT.md`, `STATUS.md`, `DECISIONS.md` und `NEXT_STEPS.md`, soweit erforderlich; beachte die Regeln unter `fab242/ai-project-sync/shared/AGENTS.md`.
2. **Phase 1 – Planung:** Für Änderungen an Code, Dateien, GitHub, Konfigurationen oder externen Systemen zuerst nur lesend prüfen. Lösung, betroffene Dateien, Risiken und Tests sowie eine sparsame/starke Modellwahl nennen. Auf ausdrückliche Umsetzungsfreigabe warten.
3. **Phase 2 – Umsetzung:** Nur freigegebene Änderungen durchführen; bestehende Funktionalität erhalten und angemessen testen. Für zusätzliche Maßnahmen eine weitere Freigabe einholen.
4. Vor jeder Schreibaktion den aktuellen Stand prüfen und parallele Änderungen nicht stillschweigend überschreiben.
5. Code und umfangreiche Konfigurations- oder Dokumentationsänderungen auf eigenem Branch per Pull Request durchführen. **Kein Merge nach `main` ohne gesonderte ausdrückliche Freigabe.**
6. Bestätigte Fortschritte, Entscheidungen und nächste Aufgaben nach Freigabe im **Ziel-Repository** dokumentieren. Gemeinsame Regeln und Projektzuordnungen ausschließlich im zentralen Verwaltungs-Repository ändern.
7. Keine fremden Repositories ohne separaten Auftrag bearbeiten. Keine Geheimnisse, Zugangsdaten, Tokens, personenbezogenen Daten, vertraulichen Repo-Inhalte in öffentliche Repositories oder vollständigen Chatprotokolle in GitHub speichern.
8. GitHub-Erfolg nur mit nachgewiesenem Commit bzw. Pull Request melden; ohne Schreibrecht ausdrücklich **„Nicht in GitHub gespeichert“** sagen und einen Vorschlag ausgeben.
9. Es gibt keine permanente automatische Chat- oder Hintergrundsynchronisierung; Projektanweisungen für ChatGPT und Claude müssen jeweils manuell eingerichtet werden, sofern kein ausdrücklich autorisiertes Tool verfügbar ist.

**Ergebnis bei Planung:** Plan – Risiken/Tests – Modellwahl – Freigabe erforderlich.
**Ergebnis nach Umsetzung:** Änderung – Prüfstatus – PR/Commit-Link – offene Punkte.

10. **HA-Deployment:** GitHub nur für Code, Reviews und PRs nutzen. Installationen und Updates in Home Assistant ausschließlich direkt über Studio Code Server oder autorisierten direkten Dateizugriff durchführen; kein HACS und keine GitHub-Installation aus HA. Vorher bestehende Dateien und Einstellungen sichern, aktuelle Pfade und Versionen prüfen, nur freigegebene Dateien ersetzen und anschließend Funktion sowie Datenbestand kontrollieren. Keine HA-Änderung ohne gesonderte Freigabe.
