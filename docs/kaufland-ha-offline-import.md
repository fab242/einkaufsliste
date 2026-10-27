# Kaufland: Offline-verifizierter Bonimport in den Home-Assistant-Store

Stand: 27.10.2026. **PR #26 ist auf main gemergt (Commit `6559dec47854`); keine Installation in Home Assistant bestätigt.**

## Grenzen und Sicherheitsmodell

`kaufland_ha_import.py` enthält nur den internen Einstieg
`async_import_verified_receipt(preference_store, receipt)`. Es gibt
**keinen registrierten Home-Assistant-Service, keine GUI, keinen Netzwerkclient,
keine Anmeldung, keinen Scheduler und keinen produktiven Bonabruf**.
Der neue Import ist daher **standardmäßig inaktiv**. Ein späterer Aufruf
benötigt eine separate Implementierungs- und Live-Freigabe.

Der Import darf ausschließlich **synthetische, vollständig geprüfte**
DE/EUR-Transaktionen verarbeiten. Er verwirft unklare Summen, Rabatte,
Rückgaben, unbestätigte GTIN/EANs oder Packungsabweichungen. Die geprüfte
Produktidentität kommt ausschließlich aus der vorher vertrauenswürdig
bestätigten Zuordnung
`preference_store.data["kaufland_verified_products"]` mit Einträgen
`{EAN: {"variant_id": "...", "pack_quantity": 500, "pack_unit": "g"}}`.
Dieses Projekt bietet **noch keinen Schreibservice** für diese Zuordnung;
bestehende `barcode_links` oder `item_selections` sind **nicht**
automatisch eine verifizierte Packungsidentität. Ohne Vorabfreigabe importiert
der Baustein nichts.

## Bestandsschutz und atomare Sicherung

Der Import verwendet denselben Home-Assistant-`Store` wie bestehende
Favoriten, Zuordnungen und Bonpreise. Diese Schlüssel bleiben unverändert.
Neu sind ausschließlich:

- `kaufland_import_keys`: bounded Liste von HMAC-SHA256-Bonkennungen,
  **nicht** die Bonnummer.
- `kaufland_import_hmac_secret`: zufällig erzeugter 256-Bit-Schlüssel,
  nur im privaten lokalen HA-Speicher. Muss für Idempotenz erhalten bleiben.
- Historische Preiszeilen in der bereits vorhandenen `receipt_prices`-Liste
  (Händler `kaufland`, bestätigte EAN, Einzelpackungspreis, Kaufdatum).

Der gesamte geänderte Zustand (Preise, Dubletten, HMAC-Secret) wird
**in einem einzigen `Store.async_save(candidate)`** gesichert.
Erst nach dessen Erfolg wird die aktive In-Memory-Referenz ersetzt.
Fehler vor Abschluss verändern den aktiven Zustand nicht. Der Store
wird beim späteren Start der Integration mit `private=True` und
`atomic_writes=True` angelegt; dabei bleiben **Pfad, Key und Store-Version 1
unverändert**. Das verbessert den Schutz gegen Teil-Dateischreibvorgänge,
ersetzt aber **kein Backup** und garantiert keine verlustfreie Speicherung
bei defektem Speichermedium. Der gemeinsame `PreferenceStore.lock`
serialisiert bereits registrierte schreibende Handler sowie diesen Import
je Konfigurationseintrag.

Vorsicht: Bereits existierende unbestätigte Bonpreise werden weder
umgeschrieben noch nachträglich mit Dublettenkennungen versehen.
Doppelte Altdaten aus manuellen Importen können nicht rückwirkend
zugeordnet werden. Die neuen HMAC-Kennungen wirken nur für Bonimporte
über die neue interne Funktion. Ein späteres Live-Frontend muss
Eingabefreigabe, Rechte und atomare Idempotenz separat abnehmen.

## Offline testen

```sh
python -m unittest test_kaufland_ha_import -v
python -m unittest discover -v
python -m unittest discover -s tests -p 'test_kaufland_de_offline.py' -v
```

Tests nutzen einen rein lokalen, simulierten `Store.async_save` mit
Dateisnapshot und Fehlerauslösung; **kein Home Assistant nötig**. Geprüft
werden Altbestände, Neustart, Doppelimport, zwei parallele Imports,
fehlgeschlagenes Speichern, unsichere Rabatte, fehlerhafte Identitäten,
Archivgrenzen und unveränderte persönliche Zuordnungen.

## Noch nicht erledigt

- Öffentlicher oder ausdrücklicher autorisierter DE Card-XTRA-Zugriff
- Echtes Belegformat (einschließlich Pfand, Gewichtsware, Rabatten)
- Sichere Authentifizierung, falls Kaufland einen solchen Zugang gewährt
- Vertrauenswürdiger Produkt-/Packungsbestätigungsdialog
- Gesonderte Freigabe für Integration in einen Benutzer-Service,
  Home-Assistant-Rollout und Liveprüfungen
