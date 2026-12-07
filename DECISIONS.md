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


- 2026-10-25: `todo.wocheneinkauf` ist die aktuelle Einkaufsliste; `todo.einkauf_favoriten` ist der unveränderte Favoritenspeicher. Die Preisintegration erhält ein änderbares `todo_entity`-Optionsfeld, damit der lokale Parse.bot-Key beim Wechsel erhalten bleibt.
- 2026-10-25: Markt und konkrete Händler-Artikelnummer werden **pro normalisiertem Listennamen** gespeichert, auch für freie Suchartikel. Nur explizit ausgewählte, noch gültige und eindeutig identifizierte Kaufland-Filialaktionen dürfen Preise anzeigen. Händler ohne angebundene Quelle speichern zunächst nur die Präferenz. Suche erfolgt nur im bereits bezahlten Cache (keine zusätzlichen API-Credits je Tastendruck).
- 2026-10-25: Vorhandene Einkauf-Flex-Karte wird aus HA als private, versionierte JS-Quelldatei in das Ziel-Repository übernommen; bestehende Einkaufstätigkeiten und eigene Favoriten bleiben bei Aktualisierung erhalten.


- 2026-10-25: Freie Produktauswahl via Open Food Facts ist **kein** Kaufland-Vollsortiment; Name/Marke/Menge/EAN werden nur nach expliziter Auswahl je Einkaufsname lokal gespeichert. Keine automatische Ähnlichkeitszuordnung.
- 2026-10-25: Open Prices ausschließlich nach manuell bestätigter EAN; deutsche, aktuelle und belegte Händlerketten-Beobachtungen tragen ein Warnlabel, auch wenn sie zur Marke Kaufland passen. Individuelle Filialverfügbarkeit und Kassentagespreis werden nicht behauptet.
- 2026-10-25: Nur aktive Suche sendet Suchbegriff an OFF; Rate-Limit sieben Sekunden je Integration, sechs Stunden Cache mit begrenzter Paginierung. Anbieter-ODbL und bestehende separate Parse.bot-Quelle beachten.


- 2026-10-25: Kaufland-Artikelnummer allein reicht nach einer Auswahl nicht mehr als Identitätsnachweis. Name, Menge, Einheit und Packungsbeschriftung müssen bei späteren Angeboten exakt übereinstimmen; fehlende alte Metadaten erfordern manuelle Bestätigung. Bei Abweichung bleibt die Präferenz sichtbar, aber es wird kein Preis übernommen.
- 2026-10-25: Auswahl-Rücksetzen entfernt nur die Store-Zuordnung zu einem normalisierten Einkaufsnamen und löscht keine Todo-Elemente, Favoriten, andere Produktpräferenzen oder Zugangsdaten. PR #11 ist wegen Konflikten mit den inzwischen gemergten PRs #12/#13 technisch überholt; nur die fehlenden, genehmigten Funktionen werden nachgeholt.


## 2026-10-26 – Direkter Home-Assistant-Rollout

**Entscheidung:** Installation und Aktualisierung der Einkaufsliste in Home Assistant erfolgen direkt über Studio Code Server bzw. autorisierten Dateizugriff. HACS und GitHub-basierte Installation innerhalb von HA werden nicht verwendet. GitHub bleibt das private System für Quellcode, Branches, PRs und Dokumentation.

**Begründung:** Das private Repository ließ sich nicht zuverlässig über HACS registrieren. Direkte Dateiübertragung trennt Entwicklung und Installation klar.

**Sicherheitsvorgaben:** Vor dem Ersetzen vorhandene Integration, Frontend-Ressource und relevante HA-Konfiguration sichern. Keine bestehenden Config-Entries, Einkaufslisten, Favoriten, Auswahlzustände oder Schlüssel überschreiben. Rollout, Neustart und Live-Test benötigen gesonderte Freigabe.

## 2026-10-26 – dm-Onlinepreise, Open-Prices-Normalpreise und lokale Bonhistorie

- Nur eine **zuvor ausdrücklich gewählte EAN** ist Identitätsgrundlage für Preise. Händlernamen und ähnliche Produkttexte reichen nicht.
- Offizielle dm-MCP-Produktpreise sind **Onlinepreise**, keine bestätigten Filialregalpreise. Ergebnisse müssen HTTPS-Links zu dm, exakte GTIN, gültigen EUR-Preis und einen eindeutig erkennbaren Produktnamen enthalten. Unbekannte Antwortformate werden verworfen; Live-Schema nach Rollout gesondert prüfen.
- Open-Prices-Normalpreise werden nur mit `price_is_discounted=false`, exakter EAN, deutschem belegtem Händlerstandort und maximal 90 Tagen Alter zugelassen. Der Preis ist als **historisch** und mit Datum kenntlich.
- Persönliche Kassenbonpreise werden nur als von Nutzern ausdrücklich eingegebene **EAN/Händler/Preis/Datum** lokal in Home Assistants `Store` gespeichert. PDF, Bonfoto, Kartennummer, Zahlungsdaten, voller Bontext und persönliche Daten sind keine zulässigen Importfelder. JSON-Import maximal 50 Zeilen je Vorgang, vollständig validiert vor Änderung; Archiveinträge können einzeln korrigiert werden.
- Preise werden nach Herkunft gekennzeichnet: dm online, öffentliche Normalpreis-Beobachtung, eigene historische Bonposition oder Kaufland-Aktion. Historische Preise dürfen nicht als heutige Regalpreise erscheinen.
- **Kein HACS**, keine automatische Installation. GitHub nur für Code und PR; HA-Deployment separat mit expliziter Freigabe, Backup und Live-Tests.

## 2026-10-26 – dm-MCP-TOON-Parser und sichere EAN-Recherche

- Der echte dm-MCP-Dienst lieferte `searchProducts` in einer JSON-RPC-Nachricht mit `structuredContent.result` als **JSON-kodierte Liste von TOON-CSV-Tabellen**. Ein erklärender Nachspann ist kein Teil der Produktdaten. Ausschließlich präzise strukturierte Felder werden interpretiert; externe Anweisungen werden ignoriert.
- Der Dienst unterstützt eine semantische Suche nach Produktnamen; eine Abfrage nur mit EAN gibt nicht zuverlässig das exakte Produkt zurück. Für die Preisaktualisierung wird der **öffentlich bestätigte Produktname samt Marke** verwendet, niemals der persönliche Einkaufslistentext.
- Ein dm-Preis ist nur mit **geprüfter EAN-8/EAN-13, eindeutigem Produkt, sicherem dm-HTTPS-Link, plausibler positiver EUR-Angabe und genau übereinstimmender EAN** zulässig. Inkonsistente Doppeleinträge werden verworfen. Preis ist online, nicht als Filialregalpreis verifiziert.
- Live-Diagnostik ausschließlich mit generischem öffentlichem Produkt und ohne private Daten; temporärer Diagnosetest wird nicht Teil der endgültigen Projektdateien. Aktualisierung auf Backend 0.6.1 erfordert separaten HA-Rollout, keine Codeänderung an der bestehenden Flex-Karte 1.11.0.


## 2026-10-26 – dm-Suche mit optionaler Sortenerweiterung

- Der bislang implementierte offizielle dm-MCP-`searchProducts`-Aufruf besitzt keinen belegten Cursor für weitere Seiten. Eine angebliche echte Pagination wäre irreführend. Für den belegten Fall "Proteinriegel" werden nach ausdrücklichem Klick maximal vier eng begrenzte, unterschiedliche Sorten-Suchbegriffe abgefragt; jeder Klick kostet höchstens einen zusätzlichen MCP-Aufruf (mit kurzlebigem Cache).
- Offizielle dm-EAN/Preis/HTTPS-URL-Validierung bleibt unverändert; im zusätzlichen Trefferstrom nur tatsächlich passende Produktkategorie/Marke berücksichtigen, bereits gezeigte EANs nicht wiederholen, nach wörtlicher Relevanz sortieren.
- Keine automatische EAN-Auswahl oder Preisübernahme, keine Vollsortimentsbehauptung, keine Änderungen der Live-HA-Instanz ohne gesonderte Freigabe.


## 2026-10-26 – Nachbesserung dm-Suche / Bedienbarkeit

- Der konkrete, vom Nutzer beobachtete Schreibfehler `Proteinrigel` wird **ausschließlich als ganzes Wort** auf `Proteinriegel` kanonisiert, bevor eine ausdrücklich vom Nutzer ausgelöste dm-Suche erfolgt. Keine allgemeine, unsichere Fuzzy-Suche und keine Änderung der strengen EAN-/Preisprüfung.
- dm als ausgewählter Markt aktiviert den passenden **dm Online**-Reiter automatisch beim Öffnen/Marktwechsel. Die freie OFF-Katalogsuche bleibt explizit verfügbar; keine Markt- oder Einkaufsauswahl wird verändert.
- Der manuelle Button für nachladbare dm-Sorten wird direkt unter der Suche angezeigt; neue, nach EAN deduplizierte Treffer werden vorne ergänzt und mit einem Ergebnisstatus erklärt. Dadurch wird der bestätigte Sportness-Riegel leichter auffindbar, ohne seine Auswahl zu automatisieren.
- Rate-Limit-Schonung und 5-Minuten-RAM-Cache wie zuvor; keine weiteren Quellen, kein Vollsortimentsversprechen, dm-Onlinepreis bleibt kein bestätigter Filialpreis. Änderungen nur auf eigenem Branch und per PR; Merge/HA-Rollout getrennt freizugeben.


## 2026-10-26 – Begrenzte automatische Sortenergänzung nur bei manueller dm-Proteinriegel-Suche

- Für `Proteinriegel` bzw. den bestätigten eigenständigen Tippfehler `Proteinrigel` wird die explizite dm-Erstsuche um **genau einen** kuratierten offiziellen Sorten-Suchbegriff (`Toffee Crisp`) ergänzt; beide Aufrufe zählen zum selben bewussten Suchvorgang. Andere Kategorien bleiben auf einem Provider-Aufruf. **Keine regelmäßigen Hintergrundabfragen** und keine Vollkatalog-/Filialverfügbarkeitszusage.
- Zusätzliche Ergebnisse zuerst anzeigen, aber **ausschließlich nach strenger EAN-/Preis-/HTTPS-Prüfung**, expliziter Kategorie-/Markenfilterung und GTIN-Deduplizierung; vorhandene reguläre Suchergebnisse bleiben erhalten. Der bestätigte Sportness-Riegel wird nicht hartkodiert und kein Produkt automatisch ausgewählt.
- Manuelle Folgeseiten verwenden nur die **übrigen** Facetten (Cookie, Pistazie, Peanut) mit maximal einer zusätzlichen Anfrage pro Klick. Scheitert die optionale erste Abfrage, wird die Grundsuche trotzdem angezeigt und die fehlgeschlagene Facette bleibt per manueller Folgeseite verfügbar.
- Begrenzt durch 5-Minuten-Cache je kanonisierter Anfrage, maximal zwölf Schlüssel sowie einen gemeinsamen asynchronen Lock gegen wiederholte parallele Provider-Abfragen. Nur öffentliche Katalogtreffer, keine geheimen Zugangsdaten oder privaten Einkaufslisten im Cache; dm-Onlinepreise sind keine garantierten Filialpreise.
- GitHub-PR und HA-Installation bleiben eigenständige Entscheidungen; weder Merge noch Live-Installation sind durch diese Umsetzung freigegeben.


## 2026-10-26 – Kaufland-Bonimport als sicherer Offline-Erstschritt

- Bis eine belastbar erlaubte deutsche Kaufland-Card-XTRA-API mit sicherem Login nachgewiesen ist, werden **keine** Kontologins, Tokens oder Live-API-Aufrufe implementiert. Ein gesperrter Adapter prüft ausschließlich vorhandene synthetische Antwortdaten.
- Für die vorliegende Freigabe bewusst CLI-first: lokale Text-PDF-Prüfung und explizite EAN-/Stückpreis-Bestätigung vor Erzeugung des JSON für den unveränderten bestehenden HA-Dienst. Keine vorgetäuschte Dashboard-PDF-Funktion.
- Unbekannte PDF-Felder/Layouts, Summendifferenzen, fehlende EAN-Bestätigung, Pfand/Rückgaben und unklare Mengen als **Fehler oder nicht importierbare Position** behandeln, niemals Beträge auf plausible Produkte raten. Bei Rabatten muss der Kunde den tatsächlich bezahlten Einzelpreis bewusst verifizieren.
- Persönliche Rohbons nicht speichern; Export nur aus minimalen Bonpreisfeldern. Lokaler Bon-Fingerabdruck zur Export-Dublettenvermeidung; serverseitige Import-Wiederholungen bleiben ein dokumentierter offener Punkt, keine unbewiesene Sicherheit behaupten.
- Code nur auf Feature-Branch, PR; Merge und Home-Assistant-Installation jeweils gesondert freigeben.


## 2026-10-27 – Einzelner PDF-Eingang und atomare manuelle Freigabe

Der iOS-PDF-Import aus PR #27 bleibt der einzige PDF-Eingang. Die Übernahme in Preiszeilen muss ausdrücklich EAN und bezahlten Einzelpreis prüfen und Preisarchiv plus PDF-Fingerprint in einem privaten atomaren Store-Snapshot persistieren. Die Packungsbestätigung aus PR #29 bleibt eine davon unabhängige ausdrückliche Benutzeraktion. Keine automatisierte Kaufland-API und kein automatischer Import.

## 2026-10-27 – Bon-Upload in der Flex-Karte, nur iPhone

- Ein generierter iOS-Kurzbefehl ist nicht importierbar: iOS akzeptiert seit iOS 15 nur von Apple signierte Kurzbefehle. Das Teilen-Menü der HA-Companion-App nimmt nur Text/URLs, keine Dateien an.
- Stattdessen erhält die Einkauf-Flex-Karte einen Upload-Knopf, der **ausschließlich auf iPhone-Geräten** (User-Agent `iPhone`/`iPod`) erscheint. Er nutzt die HA-Anmeldung der App; kein Langzeit-Token, keine URL im Gerät.
- Die Karte ist nur ein weiterer Client des **einzigen PDF-Eingangs** `import_receipt_pdf`; Bestätigung über `confirm_receipt_pending`, Verwerfen über `clear_receipt_pending`. Kein Backend-Umbau.
- EAN-Eingabe bleibt ausdrücklich je Artikel; Vorschläge nur aus bereits gewählten/bestätigten EANs, keine Namenszuordnung. Ohne Rabatt ist der Bon-Stückpreis fest, bei Rabatt muss der bezahlte Preis selbst eingetragen werden.
- Netzwerkordner-Variante (Samba + Ordnerüberwachung) verworfen: mehr Einrichtung und Abhängigkeit vom HA-Installationstyp.

## 2026-10-27 – EAN scannen und gemerkte Bon-Text-Zuordnung

- EANs werden nicht mehr abgetippt: Die Flex-Karte nutzt den Barcode-Scanner der HA-App (External Bus `bar_code/scan`). Die Karte hört nur während eines eigenen Scans auf `window.externalBus` mit und reicht jede Nachricht unverändert an Home Assistant weiter; danach wird der Originalkanal wiederhergestellt. UPC-A wird zur gleichwertigen EAN-13.
- Nach erfolgreicher Bestätigung wird „normalisierter Bon-Text → EAN“ (nur Groß-/Kleinschreibung und Leerzeichen, keine unscharfe Suche) im selben atomaren Store-Snapshot gespeichert, max. 500 Einträge, neueste Bestätigung gewinnt. Beim nächsten Import ist sie nur ein Vorschlag (`suggested_code`); ohne ausdrückliches „Geprüfte übernehmen“ wird kein Preis gespeichert.

## 2026-11-12 – Favoriten-Kategorien im Backend-Store

- Kategorien liegen im privaten Store der Integration (Schlüssel `categories`) statt in der Karten-Konfiguration: gleich auf allen Geräten, per Dienst änderbar, kein Dashboard-YAML nötig. Favoriten speichern weiterhin nur den Kategorienamen in der Beschreibung ihres Todo-Eintrags.
- „Sonstiges“ ist reservierter Auffang (immer zuletzt, nicht löschbar). Umbenannte Kategorien behalten den alten Namen als Alias, damit Favoriten nie verwaisen.
- Ohne gespeicherte Kategorien gelten die Standardkategorien bzw. die Karten-Konfiguration; keine automatische Migration.

## 2026-11-12 – Archiv gedruckter Listen

- Archiv liegt im privaten Store (Schlüssel `archive`), höchstens 10 Listen, neueste zuerst; die älteste wird beim Hinzufügen der elften verworfen.
- Die Karte steuert den Ablauf: erst Druck, dann Archiv speichern, erst danach Artikel entfernen. Im Fehlerfall lieber doppelt (Liste + Archiv) als verloren.
- Das HA-Druckskript bleibt unverändert; archiviert wird nur über den Druckknopf der Karte.
- „Wieder auf die Liste“ lässt die Archivliste bestehen (Archiv = Verlauf).

## 2026-12-06 – Drucker nur bei Bedarf einschalten

- Der Bondrucker ist normalerweise stromlos (Steckdose aus) und wird nur für den Druck eingeschaltet. Begründung: Der Drucker wird selten gebraucht und soll nicht dauernd online sein.
- Warten auf den Online-Sensor statt fester Pause; ist er nach 60 s nicht online, wird nichts gedruckt und nichts archiviert.
- Die Steckdose schaltet das Skript nur wieder aus, wenn es sie selbst eingeschaltet hat.
- Netzwerk-Einschalten des Druckers ist nicht möglich (keine Schaltfunktion in HA); die Steckdose ist der einzige Weg.
