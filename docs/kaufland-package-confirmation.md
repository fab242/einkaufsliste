# Kaufland Card XTRA – lokale Produkt- und Packungsbestätigung

Stand: 27.10.2026. **Nur im Feature-Branch `feature/kaufland-unified-receipt-confirm-20261027`, kein Merge nach `main`,
keine Installation in der laufenden Home-Assistant-Instanz.**

## Funktion

Im bestehenden Produkt-/Preisdialog der Einkauf-Flex-Karte befindet sich für
den Markt **Kaufland** eine zusätzliche, zunächst zu öffnende Sektion
„EAN und Packung bestätigen / verwalten“. Die Sektion liest ausschließlich die
im eigenen HA-Store gespeicherten Bestätigungen und die bekannten Produktvarianten.
Es erfolgt **kein** Kaufland-Login, Bonabruf, automatischer Preisimport oder
externer Request für diese Bestätigung.

Für jede Bestätigung muss die nutzende Person die EAN-8/EAN-13, eine konkrete
Variante aus dem vorhandenen Produktkatalog, Packungsmenge und Einheit (g, ml,
Stück) ausdrücklich am Produkt prüfen und das Kontrollkästchen aktiv setzen.
Vorhandene Produktauswahlen, Händlerpräferenzen, OFF-Katalogergebnisse oder
bereits gespeicherte Barcodes gelten **niemals automatisch** als bestätigte
Kaufland-Packungsidentität.

Backend-Validierung (nicht nur JavaScript): EAN-Prüfziffer, vorhandene
Varianten-ID (einschließlich punktgetrennter IDs), positive ganzzahlige
Packungsmenge bis 1.000.000, exakte Einheit, `confirmed is True`,
maximal 75 Bestätigungen. Bestehende EAN darf nur identisch erneut bestätigt
werden; jede abweichende Zuordnung benötigt zuerst einen **bewussten Widerruf**
und danach eine erneute Bestätigung.

## Lokale Speicherung und Widerruf

Die Dienste sind:

- `einkaufsliste.list_kaufland_packages`: nur lesend, gibt Variantenliste
  und Bestätigungen für den ausgewählten Konfigurationseintrag zurück.
- `einkaufsliste.confirm_kaufland_package`: speichert EAN und Variante nur
  mit ausdrücklich `confirmed: true` und strengen Feldern.
- `einkaufsliste.revoke_kaufland_package`: widerruft nur die EAN-Bestätigung.

Die Bestätigungen landen ausschließlich unter
`kaufland_verified_products` im bereits bestehenden privaten, atomaren
HA-PreferenceStore. Sie werden unter dessen gemeinsamem `asyncio.Lock`
mittels `async_save(candidate)` als vollständiger Snapshot gespeichert;
erst nach Erfolg wird der aktive In-Memory-Zustand ersetzt.

Der Widerruf löscht **keine** früheren historischen Bonpreise, Einkäufe,
HMAC-Dublettenkennungen, Favoriten oder Produktwahl. Er verhindert nur die
weitere Freigabe *neuer* Bons mit dieser EAN. Bereits manuell hinzugefügte
Preise werden nicht nachträglich umdeklariert.

Die vorhandene `kaufland_ha_import.py` liest diese Bestätigungen bereits,
ist aber weiterhin **nicht als Service registriert** und wird von den drei
neuen Bestätigungsdiensten nicht aufgerufen. Ein vollständiger Import erfordert
separate Freigabe für echten deutschen API-Zugriff und einen gesonderten
sicheren Import-Aufruf. Eine Nutzerbestätigung kann die korrekte
Produktidentität allein nicht technisch beweisen; unbekannte Daten, Pfand,
Gewichtsware und nicht bestätigte DE-Bonfelder bleiben blockiert.

## Offline-Tests

```sh
python -m unittest test_kaufland_package_confirmation -v
python -m unittest discover -v
python -m unittest discover -s tests -p 'test_kaufland_de_offline.py' -v
node --check custom_components/einkaufsliste/www/einkauf-flex-card.js
node test_einkauf_flex_packages.cjs
node test_einkauf_flex_receipts.cjs
node test_einkauf_flex_reset.cjs
```

Getestet werden Speicherung, Neustart, EAN-Prüfziffer, fehlende Zustimmung,
ungültige Varianten, Ganzzahlgrenzen, unveränderte Altdaten, konkurrierende
Bestätigungen, simulierter Schreibfehler und Widerruf; ohne echtes Konto,
Kaufland-API, Live-HA oder GitHub-Secrets.

## Version und Freigabe

Backend-Basis auf `main`: **0.6.4**, Flex-Karte auf `main`: **1.11.3**.
Der neue Feature-Branch sieht Backend **0.7.2** und Flex-Karte **1.12.1** vor.
Diese Versionsstände sind nicht als HA-installiert bestätigt.
Merge nach `main` und jede spätere Live-Installation benötigen eigene
ausdrückliche Freigaben, inklusive Prüfung und Sicherung des HA-Datenbestands.
