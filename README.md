# Einkaufsliste – Produktpreise direkt in Home Assistant

## Live-Test der Oberfläche (bereits in Home Assistant)

Im HA-Menü gibt es das **separate Dashboard „Einkaufsliste Test“** (Pfad: `/einkaufsliste-test/preise`). Diese ältere Testansicht verwendet `todo.einkauf_favoriten` als Demo-Entität, die aktuelle Einkaufsliste liegt jedoch unter `todo.wocheneinkauf`. Für die neue Einkaufskarte gilt der zuletzt dokumentierte Abschnitt zu Version 0.4.0. Produktname und Preisfeld stehen in derselben Zeile. Das Abhaken eines Produkts wird an `todo.update_item` gesendet. Nach Änderungen kann über ⟳ neu geladen werden. Für andere Listen ist die Kartenkonfiguration auf `todo_entity: todo.wocheneinkauf` oder eine andere vorhandene todo-Entität änderbar. Die im Dashboard registrierte Kartenressource ist eine eigenständig hinterlegte Inline-JavaScript-Datei. Bei Fehlern oder leerer Liste steht ein Hinweis statt eines Fantasiepreises.

**Stand 25.10.2026:** Die Integration 0.3.0 ist inzwischen direkt in Home Assistant installiert, und der automatische Kaufland-Abruf für `DE5233` hat funktioniert. Die aktualisierte 0.4.0 mit Produktdialog ist dagegen **nur in PR #11 vorbereitet**, noch nicht installiert. Nach einer Kartenaktualisierung den Browser vollständig neu laden (ggf. Strg+Umschalt+R).

## Backend-Installation nach Freigabe und Merge

Die Integrationsdateien liegen in `custom_components/einkaufsliste/`. Sie müssen nach `<HA-Konfigurationsordner>/custom_components/einkaufsliste/` installiert, Home Assistant neu gestartet und über **Einstellungen → Geräte & Dienste → Integration hinzufügen → Einkaufsliste Preisvergleich** konfiguriert werden. Dazu ein bis zwei Märkte (`dm,kaufland,aldi,nahkauf`) und die passende bestehende `todo.*`-Entität festlegen.

Die Lovelace-Karte liegt in `custom_components/einkaufsliste/www/einkaufsliste-price-card.js`. Wenn sie nicht bereits wie in der Testinstanz als Inline-Ressource registriert ist, nach `/config/www/einkaufsliste-price-card.js` kopieren und über **Einstellungen → Dashboards → Ressourcen** als `/local/einkaufsliste-price-card.js` (JavaScript-Modul) registrieren. Beispielkarte:

```yaml
type: custom:einkaufsliste-price-card
todo_entity: todo.einkauf_favoriten
# price_sensor: sensor.einkaufsliste_preisubersicht   # Optional
```

Die Karte findet ihren passenden Sensor auch automatisch am Attribut `todo_entity`, wenn die Backendintegration installiert ist. Sensorpreise und Markt erscheinen direkt neben dem Produkt. Unbekannte Preise werden als Strich angezeigt.

## Preisquellen

1. **Verifizierter HTTPS-JSON-Feed** aus der bestehenden Integration: Abfrage alle 30 Minuten, Preis maximal zwölf Stunden alt, exakte Variante, geprüfte Quelle.
2. **Open Prices (Open Food Facts, Crowdsourcing):** öffentlicher REST-Endpunkt `https://prices.openfoodfacts.org/api/v1/prices`. Der Adapter fragt für **zuvor ausdrücklich zugeordnete EAN-8/EAN-13** gemeldete Preise ab. Er akzeptiert nur belegte, höchstens vom Vortag stammende EUR-Produkte in deutschen Filialen mit erkennbarem Händler (dm, Kaufland, Aldi, Nahkauf). Anzeigen werden als **„gemeldet“** gekennzeichnet. Preise können trotzdem schon geändert sein. Die Preise müssen für eine Produktvariante explizit mit EAN verknüpft werden; **keine unsichere Zuweisung nur über Textähnlichkeit**.

Für die EAN-Verknüpfung (nach Backendinstallation):

```yaml
action: einkaufsliste.link_barcode
data:
  entry_id: "KONFIGURATIONS-ID"
  variant_id: "chicken.raw.fillet"
  barcode: "EAN-13-DES-TATSAECHLICHEN-ARTIKELS"
```

Dies ist bewusst **keine frei verfügbare Vollabdeckung** aller Händler. Ohne belegtes Sortiment oder EAN sind Preise weiterhin unbekannt. Ein direkter dm-MCP-Adapter ist **nicht** eingebaut, obwohl dm eine offizielle MCP-Schnittstelle mit Produktsuche und Preisen bereitstellt (<https://mcp.dm.de/>). Es ist auch keine verlässliche allgemeine Filialpreis-API für Kaufland, Aldi oder Nahkauf bestätigt. Keine automatischen Händler-Preise behaupten, solange die Händlerabdeckung nicht nachgewiesen ist.

## Produkterkennung

`product_catalog.py` ist ein kleiner, erweiterbarer Katalog mit eindeutigen Varianten wie „Hähnchenbrustfilet“ und „Hähnchenbrust-Aufschnitt“. Beim mehrdeutigen Namen „Hähnchenbrust“ liefert er eine Auswahl; eine gespeicherte Zuordnung kann über `einkaufsliste.choose_variant` angelegt werden. Die EAN-Validierung verhindert Tippfehler, ersetzt aber **nicht** die manuelle fachliche Zuordnung. Produktmatching ist noch nicht vollständig für beliebige Händlerprodukte.

## Entwicklerprüfung

```sh
python -m unittest discover -v
python -m compileall -q custom_components
node --check custom_components/einkaufsliste/www/einkaufsliste-price-card.js
```

**Datenschutz:** Die eigentliche Einkaufsliste bleibt lokal. Die Integration sendet nur zuvor hinterlegte Barcodes an Open Prices bzw. lädt optional einen vorkonfigurierten Preisfeed. Der Inhalt der Einkaufsliste wird nicht an Händler gesendet.

**Abnahme noch ausstehend:** Das Home-Assistant-Dashboard ist gespeichert, ein Browser-Screenshot ist mit der aktuellen HA-Verbindung nicht möglich. Eine vollständige Backendinstallation und echte Händlerpreis-Abdeckung wurden noch nicht verifiziert.

## Ausbau: HACS und direkter dm-Produktabruf (PR für Version 0.2.0)

Das Repository enthält jetzt eine `hacs.json` und eine aktualisierte Integrationsversion. Für **private** GitHub-Repositories muss die verbundene HACS-GitHub-Anmeldung das Repository lesen dürfen; die bloße Existenz der Metadaten garantiert keine Installation. Bei fehlendem HACS-Zugriff können die Dateien aus `custom_components/einkaufsliste/` mit Studio Code Server oder File Editor manuell nach `/config/custom_components/einkaufsliste/` kopiert werden. Eine bestehende Installation vorher sichern, Home Assistant nach Dateikopien neu starten, Integration unter „Geräte & Dienste“ hinzufügen und den Sensor überprüfen. **Die Dateikopien und der Neustart sind in dieser Sitzung noch nicht erfolgt.**

Der neue `dm_mcp.py`-Adapter fragt den offiziellen dm-MCP-Server über das Tool `searchProducts` mit einer zuvor bestätigten EAN ab. Die Preisanzeige akzeptiert nur strukturierte JSON-Produkte mit exakt übereinstimmender GTIN, positivem Zahlenpreis und offizieller HTTPS-dm-Produktseite. Das Produkt wird als **dm · online** angezeigt und ist ausdrücklich **kein bestätigter Preis einer bestimmten Filiale**. Antworten in anderen oder unklaren Formaten führen zu keinem Preis. Die Live-Antwortstruktur/Verfügbarkeit des Servers wurde noch nicht an Home Assistant validiert. Es werden nur ausdrücklich lokal gespeicherte Barcodes an dm übermittelt, keine vollständigen Einkaufslisten.

Die Preis-Karte bietet bei mehrdeutigen Begriffen ein Dropdown direkt am Artikel. Das Dropdown wird erst nutzbar, wenn die Backendintegration installiert ist und den passenden Preisübersichtssensor samt Variantenkandidaten bereitstellt. Entscheidungen werden per `einkaufsliste.choose_variant` lokal gespeichert. Die in Home Assistant angelegte separate Ansicht `/einkaufsliste-test/preise` verwendet weiterhin die bestehende Liste `todo.einkauf_favoriten` und bleibt auch ohne Backend als Preisplatzhalter nutzbar.

Das offene **Datenproblem** bleibt: Ohne identifizierte Einzelartikel/EAN bzw. überprüfte Händlerfeeds keine verlässlichen Preise. Für Aldi, Kaufland und Nahkauf liefert Open Prices punktuelle belegte Beobachtungen, jedoch keine vollständigen tagesaktuellen Filialpreiskataloge. Preisquelle und Aktualität immer anzeigen; keine fehlenden Preise erfinden.


## Kaufland Erfurt T.E.C.: Parse.bot-Filialaktionen (Integration 0.3.0)

**Filiale:** Kaufland Erfurt-Daberstedt (T.E.C.), Hermsdorfer Straße 4, 99099 Erfurt, ID **DE5233**.

Der Drittanbieter [Parse.bot Kaufland API](https://parse.bot/marketplace/d8526014-c2b3-4d59-914b-be4f815adab5/kaufland-de-api) stellt mit dem GET-Endpunkt
`https://api.parse.bot/scraper/e55f8db6-78ff-4b7c-ab09-dcea5a2e8b37/get_offers_by_store?store_id=DE5233`
strukturierte **Filialaktionsangebote** bereit. Dies sind keine bestätigten Kassenzettelpreise oder regulären Regalpreise. Eine eigenständig über Parse.bot getestete Antwort für DE5233 enthielt am 25.10.2026 **711** Angebotspositionen. Ein automatischer Abruf aus Home Assistant ist noch nicht live abgenommen.

### Einrichten nach gesonderter Merge- und HA-Installationsfreigabe

1. Integration und JS-Kartendatei aktualisieren; vor einer HA-Installation die bestehende Version sichern.
2. Unter **Einstellungen → Geräte & Dienste → Einkaufsliste Preisvergleich → Konfigurieren** den Markt `kaufland` wählen; für `kaufland_store_id` `DE5233` eintragen.
3. Im Passwortfeld `parsebot_key` den **persönlichen Parse.bot-API-Key** direkt in Home Assistant hinterlegen. Feld bei späteren Änderungen leer lassen, um den gespeicherten Schlüssel zu behalten. Niemals Schlüssel per Chat oder GitHub übertragen.
4. Aktualisierten Preisübersichtssensor und Karte prüfen. Die Karte zeigt Vorschläge zu einzelnen Einkaufsartikeln, wenn eine eindeutige Produktvariante feststeht. **Erst nach manuellem Auswählen einer konkreten Kaufland-Artikelnummer** wird ein Aktionspreis angezeigt. Mehrdeutige Einkaufsbegriffe zuerst über die bereits vorhandene Variantenauswahl klären.

Die Liste `todo.einkauf_favoriten` und die Checkboxen bleiben erhalten. Die Automatik ändert keine Einkaufslisteneinträge.

### Vollständiges Beispiel für manuelle Zuordnung

Falls die Kartenauswahl nicht genutzt wird, kann eine **zuvor überprüfte** Artikelnummer über **Entwicklerwerkzeuge → Aktionen** zugeordnet werden. Die `entry_id` stammt aus dem HA-Preisübersichtssensor, dessen Attribut `entry_id` angezeigt wird.

```yaml
action: einkaufsliste.link_kaufland_offer
data:
  entry_id: "DEINE_TATSAECHLICHE_KONFIGURATIONS_ID"
  variant_id: "eggs.ten"
  article_no: "01192993"
```

Beispiel: `01192993` war am 25.10.2026 die vom Nutzer abgerufene Kaufland-`kl_nr` für zehn Freilandeier Größe L. Das ist nur eine **konkret zu bestätigende Zuordnung**, keine universelle Eier-Auswahl.

Zuordnung entfernen:

```yaml
action: einkaufsliste.unlink_kaufland_offer
data:
  entry_id: "DEINE_TATSAECHLICHE_KONFIGURATIONS_ID"
  variant_id: "eggs.ten"
```

### Verlässlichkeit, Ausgaben und Datenschutz

- Der Key wird ausschließlich als Home-Assistant-Konfigurationseintrag gespeichert, nicht in Sensor-Attributen, Lovelace, GitHub oder Protokollen ausgegeben. Die HA-Konfigurationsspeicherung ist **nicht als verschlüsselt garantiert** zu betrachten; sichere Zugriffsrechte und HA-Backups.
- Nur bei Markt `kaufland` und hinterlegtem Schlüssel wird der Drittanbieter aufgerufen. Erfolgreiche Abfragen werden während des laufenden HA-Prozesses für maximal 24 Stunden gecacht; bei Fehlern wird höchstens stündlich neu versucht. **Nach HA-Neustart kann sofort ein weiterer kostenpflichtiger API-Abruf erfolgen.**
- Vor/nach Ablauf des vom API-Produkt gelieferten `valid_from`/`valid_to` wird es nicht angezeigt; Produkte ohne eindeutige Einheiten, Preis oder Artikelnummer werden ignoriert. Ein Artikel muss exakt einer manuell gespeicherten Variante zugeordnet sein; mehrdeutige Preise werden verworfen.
- Nur Anzeigen: „Kaufland · Aktion bis … · Parse.bot“. Keine Filial-Verfügbarkeitsgarantie. Kein Verkaufspreis ohne verifizierte Zuordnung.
- API-Limits, Preise, Nutzungserlaubnis und Drittanbieter-Ausfälle gesondert kontrollieren.
- Sensor-Attribute zur Diagnose: `kaufland_store_id`, `kaufland_api_configured` (Boolean), `kaufland_offer_count`, `kaufland_last_checked`, `kaufland_fetch_error`, `kaufland_article_links_count`.


## Geplant in PR #11: Produktauswahl direkt in der Einkauf-Flex-Karte (Version 0.4.0)

**Wichtige Trennung:** Die eigentliche aktive Einkaufsliste ist `todo.wocheneinkauf`. Die bisher zum Preistest genutzte `todo.einkauf_favoriten` enthält nur Favoriten und nicht automatisch die aktuellen Einkäufe. Die ursprüngliche `einkauf-flex-card` bleibt unverändert.

Der Branch `feature/per-item-shop-offers-20261025` enthält als **neues, optionales Kartenelement** `custom_components/einkaufsliste/www/einkauf-flex-price-card.js` (`custom:einkauf-flex-price-card`), abgeleitet vom auf Home Assistant vorhandenen Flex-Kartenstand 1.8.0. Dieses Element übernimmt die bisherige Favoriten-, Such-, Symbol-, Mengen-, Checkbox- und Druckbedienung und ergänzt zu *jedem offenen Produkt* einen kleinen Button für die Produktauswahl.

Der Dialog:
1. Zeigt den aktuellen Markt und erlaubt die Wahl zwischen Kaufland, dm, Aldi und nahkauf.
2. Durchsucht beim Markt Kaufland die **bereits automatisch geladenen und geprüften gültigen Filialaktionen**, ohne pro Suche weitere Parse.bot-Abfragen zu verursachen.
3. Zeigt Produktname, Packungsgröße, Aktion bis und Preis; erst nach **expliziter Auswahl** wird eine Kaufland-Artikelnummer als persönlicher Artikelvorschlag bestätigt.
4. Speichert pro normalisiertem Einkaufsbegriff **Markt und Produktwahl lokal über Home-Assistant-Store** (unabhängig davon, ob der Eintrag aus einem Favoriten oder aus dem Such-/Eingabefeld kam).
5. Ermöglicht spätere Änderungen und das vollständige Zurücksetzen durch denselben Button.
6. Hält die Entscheidung bei späteren Einkaufslisten bereit. Bei abgelaufener Aktion, fehlender Quelle oder veränderter Marke/Packungsgröße wird **kein alter Preis** verwendet.

**Andere Märkte:** dm, Aldi und nahkauf lassen sich bereits als persönliche Marktpräferenz speichern; eine verlässliche Produktsuche mit Preisen ist über diesen neuen Dialog erst nach dem Anschluss entsprechender Marktadapter möglich. Der bereits separat existierende dm-MCP-/EAN-Ansatz bleibt unverändert.

### Installation erst nach gesonderter Merge- und HA-Freigabe

1. PR #11 prüfen und CI abwarten. Merge nach `main` nur ausdrücklich und gesondert.
2. Danach Integration `0.4.0` installieren (bei Home Assistant über den eingerichteten File-editor-Zugriff möglich), vorherige `0.3.0` sichern, Konfiguration prüfen und Home Assistant neu starten.
3. Für `todo.wocheneinkauf` **zusätzlich** einen Einkaufsliste-Konfigurationseintrag mit Markt `kaufland` und `DE5233` anlegen (bisheriger Favoriten-Preissensor bleibt unverändert). API-Key nur in Home Assistant eintragen. Die neue Karte findet den **Preissensor für die richtige todo-Entität** anhand seines Attributes `todo_entity`.
4. Neue JS-Kartenressource als Modul registrieren und **nur die vorhandene Einkaufskarten-Komponente** im Dashboard auf `custom:einkauf-flex-price-card` umstellen. Die alte JS-Ressource als Rückfallmöglichkeit nicht löschen. Konfiguration nach dem Wechsel:

```yaml
type: custom:einkauf-flex-price-card
entity: todo.wocheneinkauf
favorites: todo.einkauf_favoriten
symbols: todo.einkauf_symbole
title: Einkaufsliste
print_script: script.einkaufszettel_drucken
```

5. In der bestehenden Einkaufsliste z. B. `Eier` und `Wasser` durch den neuen Button testen, Produkt und Marke konkret wählen, erneut hinzufügen und die Wiederverwendung prüfen. Auch unbekannte Einträge aus der freien Suche testen. Der separate bisherige Preisvergleich `/einkaufsliste-test/preise` wird zunächst **nicht gelöscht**.

### Services der Version 0.4.0

- `einkaufsliste.search_product_offers`: Nur lokaler Angebotssuchdienst (Response-Only) mit `entry_id`, `market`, `query`.
- `einkaufsliste.set_product_choice`: `entry_id`, `product`, `market`, `article_no` (optional). Bei Kaufland müssen Artikelnummer und aktuelles Angebot **eindeutig** übereinstimmen.
- `einkaufsliste.clear_product_choice`: `entry_id`, `product`. Entfernt die pro Einkaufsbegriff gespeicherte Auswahl.

Die Bestandsservices `choose_variant`, `link_barcode`, `link_kaufland_offer` und `unlink_kaufland_offer` bleiben verfügbar. Auswahl und Artikelsuche lesen die Kaufland-Angebote nur aus dem Cache; der Preisadapter selbst prüft Filiale, Datum und Mengen. Andere Märkte werden nicht unbemerkt als Ersatz verwendet.
