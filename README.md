# Einkaufsliste – Produktpreise direkt in Home Assistant

## Live-Test der Oberfläche (bereits in Home Assistant)

Im HA-Menü gibt es das **separate Dashboard „Einkaufsliste Test“** (Pfad: `/einkaufsliste-test/preise`). Es verwendet derzeit `todo.einkauf_favoriten` als Demonstration mit echten Listeneinträgen, **ohne Einkaufspreise zu erfinden**. Produktname und Preisfeld stehen in derselben Zeile. Das Abhaken eines Produkts wird an `todo.update_item` gesendet. Nach Änderungen kann über ⟳ neu geladen werden. Für andere Listen ist die Kartenkonfiguration auf `todo_entity: todo.wocheneinkauf` oder eine andere vorhandene todo-Entität änderbar. Die im Dashboard registrierte Kartenressource ist eine eigenständig hinterlegte Inline-JavaScript-Datei. Bei Fehlern oder leerer Liste steht ein Hinweis statt eines Fantasiepreises.

**Browser nach der Bereitstellung neu laden** (ggf. mit Strg+Umschalt+R). Die Dashboard-Ansicht ist live in Home Assistant vorhanden, die aktualisierte Python-Backendintegration **nicht** installiert.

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
