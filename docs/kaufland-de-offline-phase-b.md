# Kaufland Card XTRA: Offline-DE-Adapter (Phase B, 2026-10-27)

**Status: experimentell, ausschließlich Feature-Branch. Kein Merge nach main, kein HA-Deployment.**

`custom_components/einkaufsliste/kaufland_de_offline.py` ist ein
standardmäßig inaktives, rein funktionales Modul. Es führt keine Netzwerkaufrufe,
Anmeldung, Dateizugriffe, geplanten Abrufe, HA-Services oder Datenpersistenz aus.
Die bestehende gesperrte Abruffunktion in `kaufland_receipt_api.py` bleibt unverändert.
Ein vollständiger automatischer Betrieb ist **nicht** Bestandteil dieser Phase.

## Eingabe und Ausgabe

`parse_synthetic({"transactions": [...]}, secret=..., known_keys=frozenset())`
akzeptiert maximal 20 synthetische DE/EUR-Belege (je 75 Positionen und maximal
256 KiB Gesamtgröße) mit `id`, `date` (YYYY-MM-DD), `country`, `currency`,
`positions` und optional `refundPositions`. Positionen haben `name`,
`quantity`, `quantityUnit`, `unitPrice` und `total` in **Ganzzahl-Cent**,
sowie optional `gtin`. Andere reale API-Schemata gelten ausdrücklich **nicht**
als unterstützt. Keine EAN wird aus Produktnamen abgeleitet.

Rückgabe: sichere Vorschauen mit Kauftag, Artikeln, EAN (nur bei gültiger Prüfziffer),
Preisen, Prüfkennzeichen und eine Menge HMAC-SHA-256-Dublettenkennungen.
Die Schlüssel werden mit einem privat aufzubewahrenden, mindestens 32 Byte langen
zufälligen Secret aus der Beleg-ID abgeleitet. Secret, Rohbon, Beleg-ID, Benutzerdaten
und Token dürfen nicht in GitHub, Diagnose-Logs oder CI-Artefakte gelangen.

Rabatte, Rückgaben, fehlende EAN und inkonsistente Mengen/Preise werden konservativ
behandelt: inkonsistente Beträge werden abgelehnt, unklare Preise sind nicht
automatisch übernahmefähig. Die vom Parser berechnete Berechtigung bedeutet
**noch keine Freigabe zur Übernahme**: Die Packungs-/EAN-Zuordnung muss bereits
aus einer vertrauenswürdigen, ausdrücklich bestätigten Produktidentität stammen.
Eine zukünftige Integration muss Preisübernahme und Dublettenindex atomar
persistieren, sonst entstehen bei Abstürzen Mehrfachimporte. Bestehende Daten
werden durch dieses Modul nicht verändert.

## Offline-Test

```sh
python -m unittest discover -s tests -p 'test_kaufland_de_offline.py' -v
```

Tests verwenden ausschließlich synthetische Belege; kein echtes Konto nötig.

## Vor späterem Produktiveinsatz offen

- Deutsche Card-XTRA-API-Kompatibilität und autorisierte Nutzungsbedingungen
- Sichere, separat genehmigte Authentifizierung ohne Passwortablage
- Serverseitige atomare Dublettenpersistenz und idempotente Importe
- EAN/Packungszuordnung, Positionen mit Rabatten, Pfand, Rückgaben und Gewichtsware
- Home-Assistant-UI, Scheduler, Betriebslimits und getrennte Live-Freigabe

**Kein Kaufland-Login, kein Live-Test und kein HA-Zugriff in Phase B.**
