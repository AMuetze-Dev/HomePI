# homepi-bestellungen

Bestelllisten je Verkäufer: Mengen antippen, PDF öffnen, am Telefon vorlesen,
zurücksetzen. Gebaut für ein Tablet und eine unsichere Hand - deshalb große
Ziele, eigene Ziffern statt der Bildschirmtastatur, überall ein „Rückgängig“.

## Was man wissen muss

- **`BESTELLUNGEN_SCHLUESSEL`** verschlüsselt Kundennummer und Zugangsdaten
  (Fernet). Ohne ihn läuft das Bestellen, nur die Zugangsdaten antworten mit
  503. Geht er verloren, sind sie es auch. Erzeugen:

  ```bash
  uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
  ```

- **Nichts wird gelöscht.** Verkäufer und Produkte bekommen `entfernt_am`,
  Bestellungen tragen Namen, Packung und Menge selbst. So bleibt eine alte
  Bestellung lesbar.
- **Ein Verkäufer, ein offener Zettel je Tag.** Ein zweites PDF am selben Tag
  aktualisiert ihn; erst „Zurücksetzen“ schließt ihn ab.
- **Excel-Import:** Der Name des Blatts ist der Name des Verkäufers. Feste
  Namen kennt der Import nicht. Mengen übernimmt er nicht.

## Aufbau

`dienst.py` entscheidet, `einlesen.py` liest Excel, `zettel.py` malt das PDF,
`speicher.py` macht I/O, `router.py` übersetzt. Die Oberfläche liegt in
`services/web/src/module/bestellungen/`; das Tippverhalten dort in `tippen.ts`.

## Prüfen

```bash
make test-modul N=bestellungen
```
