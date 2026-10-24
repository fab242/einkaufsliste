# einkaufsliste

## Stand: erweiterbarer Prototyp

Ein strenger Produktkatalog unterscheidet Hähnchenbrustfilet von Hähnchenbrust-Aufschnitt und erkennt mehrdeutige Bezeichnungen. Die Python-Module sind derzeit **noch keine installierbare Home-Assistant-Integration**.

### Bestandteile

- `product_catalog.py`: eindeutige Varianten-IDs, manuelle Klärung bei Mehrdeutigkeit.
- `shopping_preferences.py`: ein oder zwei Märkte (`kaufland`, `aldi`, `dm`, `nahkauf`) und Produktpräferenzen lokal als JSON sichern. Explizite Produktvarianten gehen Vorlieben vor.
- `shopping_planner.py`: verifizierte, zeitnahe und einheitskompatible Preisangebote je Produktvariante vergleichen; veraltete, nicht vergleichbare und fehlende Angebote kennzeichnen. Vergleicht Grundpreise pro Einheit; angezeigter Einzelpreis ist der Preis der ausgewählten Packung.
- `home_assistant_adapter.py`: Antwort von Home Assistants `todo.get_items` (aus einer bestehenden Einkaufsliste) in einen Lese-Plan umwandeln. Noch keine Live-Verbindung oder HA-Oberfläche.

### Beispiel (mit ausdrücklich fiktivem Testangebot)

```python
from datetime import datetime, timezone
from decimal import Decimal
from shopping_planner import Offer, choose_offer

test_offer = Offer("kaufland", "chicken.raw.fillet", "Testfilet 500 g",
                   Decimal("4.99"), Decimal("500"), "g",
                   datetime.now(timezone.utc), "https://example.test/")
print(choose_offer("Hähnchenbrustfilet", [test_offer], ["kaufland", "dm"]))
```

### Tests

Python 3.10+ ohne externe Laufzeit-Abhängigkeiten: `python -m unittest discover -v`. Ein GitHub-Actions-Workflow ist eingerichtet.

### Noch nicht umgesetzt

- Echte Home-Assistant-Integration (Installation, Einrichtung, Dashboard/Sensoren, automatische Synchronisierung).
- Live-Datenadapter für dm, Kaufland, Aldi und Nahkauf; Preisbelege/Produkt-Mapping sind notwendig. **Der Prototyp behauptet keine Live-Preise.**
- Umfassender Produktkatalog mit EAN, Marken, Einheitenskalierung (g/kg, ml/l) und lokaler Filialverfügbarkeit.
- Regelmäßige Preisaktualisierung und UI für Rückfragen und Marktwechsel.

Ziel ist eine sichere schrittweise Integration; unbekannte Werte bleiben unbekannt.
