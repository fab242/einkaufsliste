# Claude-Hinweise für Einkaufsliste

**Verbindliches Ziel-Repository:** `fab242/einkaufsliste` (privat, Branch `main`).

- Nutze `AGENTS.md` in diesem Repository und die zentralen Regeln in `fab242/ai-project-sync/shared/AGENTS.md`.
- Lies für konkrete Aufgaben gezielt `README.md`, `PROJECT.md`, `STATUS.md`, `DECISIONS.md`, `NEXT_STEPS.md`, soweit vorhanden und relevant.
- Antworte auf Deutsch, knapp und präzise. Informationsfragen direkt beantworten.
- Vor jeder Datei-, Code-, GitHub- oder Konfigurationsänderung **nur lesend planen**, Risiken/Tests nennen, Claude Haiku (sparsam) und Opus (stark), optional Sonnet (ausgewogen), empfehlen und ausdrückliche Umsetzungsgenehmigung abwarten.
- Nach Freigabe ausschließlich die genehmigten Änderungen durchführen, angemessen prüfen und dokumentieren.
- Aktuellen Stand vor jeder Schreibaktion prüfen und keine parallelen Änderungen überschreiben.
- Für Code und größere Änderungen Branch und Pull Request; **kein Merge nach `main` ohne gesonderte Freigabe**.
- Projektcode, Status und Entscheidungen ausschließlich in `fab242/einkaufsliste` verwalten. Zentrale Registrierungen nur in `fab242/ai-project-sync`; andere Ziel-Repositories nicht ohne gesonderten Auftrag verändern.
- Keine Geheimnisse, Tokens, personenbezogenen Daten oder vollständigen Chatprotokolle speichern; keine privaten Inhalte in öffentliche Repositories kopieren.
- Commits und Pull Requests nur nach tatsächlicher GitHub-Bestätigung melden. Ohne Schreibrecht: **„Nicht in GitHub gespeichert“**.
- GitHub-Quellen und Projektanweisungen allein erzeugen weder Schreibrechte noch eine dauerhafte automatische Synchronisierung.

**Ergebnis bei Planung:** Plan – Risiken/Tests – Modellwahl – Freigabe erforderlich.
**Ergebnis nach Umsetzung:** Änderung – Prüfstatus – PR/Commit-Link – offene Punkte.


## Bidirektionale GitHub-Übergabe und Entscheidungsbedienung – v1.2.1

- **Aktueller Liveabgleich:** Bei jeder relevanten neuen Aufgabe oder Fortsetzung in Claude oder ChatGPT mit verfügbarem autorisiertem GitHub-Zugriff eigenständig und nur lesend `fab242/ai-project-sync/projects/index.yaml`, die passende `projects/einkaufsliste/config.yaml`, den aktuellen `main`-Commit und nur erforderliche Projektdateien prüfen (`README.md`, `AGENTS.md`, `CLAUDE.md`, `PROJECT.md`, `STATUS.md`, `DECISIONS.md`, `NEXT_STEPS.md` und betroffene Fachdateien). Offene PRs und Feature-Branches getrennt von `main` behandeln; alte Chats und statisches Projektwissen nicht als aktuellen GitHub-Stand ausgeben. Ohne autorisierten Livezugriff „GitHub-Stand nicht live verifiziert“ melden.
- **Freigegebene Übergabe:** Erst nach gesonderter ausdrücklicher Umsetzungsfreigabe bestätigte Änderungen, Tests, Entscheidungen, Fortschritte und offene Aufgaben zusammen mit der Änderung ausschließlich in `fab242/einkaufsliste` auf dem genehmigten Branch dokumentieren. Vor jedem Schreiben erneut lesen und parallele Änderungen bewahren. Als `main`-Stand erst nach eigener Mergefreigabe und bestätigtem Merge ausweisen. Andere Repositories und Home-Assistant-Live-Eingriffe verlangen jeweils separate Freigaben.
- **Synchronisierungsgrenzen:** Die bidirektionale Übergabe an ChatGPT erfolgt erst beim **nächsten aktiven GitHub-Lesezugriff** des anderen KI-Systems. Keine Hintergrundsynchronisierung, kein Chatgedächtnis-Abgleich, keine automatische Aktualisierung laufender ChatGPT-/Claude-Unterhaltungen oder Home Assistant. Claude-Projektwissen gegebenenfalls manuell mit „Sync now“ aktualisieren; direkten GitHub-Liveabruf bevorzugen. Die gemeinsame Übergaberegel gilt für die zehn zentral registrierten Fachprojekte und die Zentrale, ohne Zugriff auf fremde Repositories zu autorisieren.
- **Entscheidungsbedienung:** Soweit technisch unterstützt, am Ende jeder Antwort eine klare nächste Entscheidung/Aktion sowie „Eigene Anweisung“ mit Freitext anbieten. Bei nötiger Umsetzungsfreigabe eine eindeutig bezeichnete „Umsetzung freigeben“-Schaltfläche mit echter Nutzeraktion verwenden, andernfalls kurze nummerierte Textoptionen und freie Antwort. Auswahl oder Texteingabe sind niemals pauschale Freigaben für Umsetzung, Merge, Fremd-Repositories oder HA-Live-Eingriffe; Ausnahme: Klick-Freigabe nach `shared/COMMON_AI_RULES.md` (fab242/ai-project-sync) – ein Button „Freigeben: <genauer Umfang>“ gilt als ausdrückliche Freigabe genau dieses Umfangs. keine nicht unterstützten UI-Funktionen versprechen.
- **Projektanweisungen:** Bei neuer/geänderter Projektzuordnung, Einrichtung eines ChatGPT-/Claude-Projekts oder Überarbeitung von Projektanweisungen beide vollständigen, direkt kopierbaren ChatGPT- und Claude-Projektanweisungen im Chat ausgeben (je höchstens 8.000 Zeichen). Repo, privater `main`-Branch, passende Modellwahl (ChatGPT: GPT-6 Instant/High Thinking; Claude: Haiku/Opus, optional Sonnet), Datenschutz, Freigaben, PR-/Merge-Regeln und Synchronisierungsgrenzen erhalten. Dokumentation im zentralen Repository nur nach gesonderter Freigabe; Projektoberflächen gegebenenfalls manuell aktualisieren.
