# Einkaufsliste – Home Assistant Preisübersicht

## Installation (Feature-Branch; noch nicht produktiv erprobt)

Das Verzeichnis `custom_components/einkaufsliste` in den Ordner `config/custom_components/` deiner Home-Assistant-Installation kopieren. Home Assistant neu starten und unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** die Integration „Einkaufsliste Preisvergleich“ auswählen. Danach eine vorhandene `todo.*`-Entität auswählen (als Entity-ID eingeben), ein oder zwei Märkte aus `dm, kaufland, aldi, nahkauf` setzen und optional eine HTTPS-Quelle geprüfter Angebote hinterlegen.

Die Integration **liest nur** `todo.get_items`, ändert die Einkaufsliste nicht und erstellt den Sensor `Einkaufsliste Preisübersicht`. Das Sensor-Attribut `items` enthält pro offenem Artikel `status`, `market`, `price_eur`, `observed_at`, `source` oder bei Mehrdeutigkeit `candidates`. Der Sensor-Zustand zählt die Artikel mit gültigem Preis. Ein Preis erscheint nur, wenn die exakte Produktvariante bekannt ist und der eingelesene Preis jünger als zwölf Stunden ist. Das Polling läuft alle 30 Minuten. Ohne angebundenen Feed erscheinen **keine erfundenen Preise**.

### Marktauswahl und Varianten klären

Über die Integrationseinstellungen können die Märkte jederzeit angepasst werden. Alternativ stehen zwei Aktionen bereit:

```yaml
action: einkaufsliste.set_markets
data:
  entry_id: "HIER_ENTRY_ID_AUS_HA"
  markets: ["dm", "kaufland"]
```

```yaml
action: einkaufsliste.choose_variant
data:
  entry_id: "HIER_ENTRY_ID_AUS_HA"
  product: "Hähnchenbrust"
  variant_id: "chicken.raw.fillet"
```

Mögliche Kandidaten stehen im Sensorattribut `items`; eine Variante wird nur akzeptiert, wenn sie für den eingegebenen Produktnamen zulässig ist. Die Entscheidung wird in Home Assistants lokalem `.storage`-Bereich gespeichert und bei künftigen Einkäufen berücksichtigt. Explizit eingegebene Varianten haben Vorrang.

### Preisquellen – aktueller Stand

**Automatischer Abruf:** Ein konfigurierbarer, vom Betreiber verifizierter HTTPS-JSON-Feed wird regelmäßig abgefragt. Er ist **kein** offizieller Händleradapter. Der Betreiber des Feeds ist für korrekte Varianten-IDs, Preise, Preiseinheiten, Laden-/Regionalbezug und Belege verantwortlich. Er muss die vollständigen Produkte und Mengen exakt zuordnen. Kein unbestätigtes Freitext-Matching.

Beispielpayload, **rein fiktive Testdaten, nicht zum Einrichten als reale Quelle verwenden**:

```json
{
  "offers": [{
    "market": "kaufland",
    "variant_id": "chicken.raw.fillet",
    "article_name": "Hähnchenbrustfilet 500 g",
    "price_eur": "4.99",
    "quantity": "500",
    "unit": "g",
    "observed_at": "2026-10-24T20:00:00+00:00",
    "source": "https://example.org/verified-product",
    "verified": true
  }]
}
```

**Nicht verfügbar:** Es gibt bislang **keine direkt angebundenen Live-Preis-APIs** für dm, Kaufland-Filiale, Aldi oder Nahkauf. dm betreibt einen offiziellen MCP-Server (<https://mcp.dm.de/mcp>) mit Produktdetail/Preisfunktionen; für eine sichere Live-Anbindung müssen dessen Tool-Schemas und die eindeutige Zuordnung konkreter Artikel noch geprüft und implementiert werden. Die Kaufland Marketplace Seller API liefert **keine Garantie** für Filialpreise. Vollständige reguläre Preise für Aldi/Nahkauf sind ebenfalls nicht als zugängliche standardisierte API bestätigt.

### Anzeige neben der Einkaufsliste

Ein einfaches Dashboard kann eine Markdown-Karte mit den Sensorattributen darstellen; die bestehende Standard-Todo-Karte selbst wird **nicht** verändert:

```yaml
type: markdown
content: |
  {% set rows = state_attr('sensor.einkaufsliste_preisubersicht', 'items') or [] %}
  {% for item in rows %}
  - {{ item.name }}:
    {% if item.status == 'priced' %}
      {{ item.price_eur }} € ({{ item.market }})
    {% elif item.status == 'ambiguous' %}
      Variante wählen: {{ item.candidates | join(', ') }}
    {% else %}
      kein bestätigter Preis
    {% endif %}
  {% endfor %}
```

**Hinweis:** Die tatsächliche Sensor-Entity-ID unter Entwicklerwerkzeuge → Zustände prüfen und im Beispiel ersetzen.

### Entwicklerprüfung

```sh
python -m unittest discover -v
python -m compileall -q custom_components
```

Die Integration benötigt Home Assistant zur Laufzeit. Die reinen Parser- und Planer-Tests laufen ohne Home Assistant. Ein realer HA-Installationstest, ein UI-Abnahmetest und eine verifizierte Preisquelle sind weiterhin ausstehend. Daten bleiben lokal in Home Assistant, sofern nicht ausdrücklich ein externer Preisfeed konfiguriert wurde. Der Feed erhält keine Einkaufsliste als Request-Daten; er liefert seine Angebotsliste unabhängig.
