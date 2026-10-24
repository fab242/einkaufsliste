# einkaufsliste

## Produkterkennung (erster technischer Baustein)

Der erweiterbare Katalog in `product_catalog.py` unterscheidet Produktarten über eindeutige Varianten-IDs. Der Suchbegriff `Hähnchenbrustfilet` ergibt rohes Fleisch, `Hähnchenbrust-Aufschnitt` dagegen Brotbelag. Die Eingabe `Hähnchenbrust` liefert mehrere Kandidaten und verlangt einmalige Klärung. Eine gespeicherte Präferenz darf nur mehrdeutige Eingaben auflösen, explizite Angaben werden nicht überschrieben. Unbekannte Eingaben werden **nicht** geraten.

Tests: `python -m unittest discover -v` (Python 3.10+).

**Noch nicht implementiert:** Home-Assistant-Anbindung, dauerhafte Präferenzspeicherung, vollständiger Produktkatalog, echte Händlersuche und Preise für Kaufland/Aldi/dm/Nahkauf. Vor dem Preisvergleich müssen Variante, Packungsgröße und Qualität der Daten abgesichert werden.
