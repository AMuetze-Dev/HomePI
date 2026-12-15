# homepi-einkaufsliste

Gemeinsame Liste mit den Angeboten der Woche

Artefakt im HomePI-Gateway. Grundgeruest kommt aus `homepi-core`:
Einstellungen, Logging, `/health`, `/info`, Fehlerformat, Anfrage-Kennung.

**Fuer Agenten: [AGENTS.md](AGENTS.md)** - dort steht, was zu tun ist.

## Entwickeln

```bash
make dev                  # Umgebung hoch (Frontend 5173, API 18000)
uv sync
uv run ptw . --now        # Unit-Tests im Watch-Modus
```

Integrationstests brauchen die laufende Datenbank:

```bash
DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m ''
```

## Alexa

Alle fuenf Minuten und auf Knopfdruck gleicht das Artefakt sich mit der
Alexa-Einkaufsliste ab. Den Zugang zu Amazon hat Home Assistant (Integration
"Alexa Devices"); hier stehen nur Adresse, Token und Kennung der Liste
(`EINKAUFSLISTE_HA_*`, einzutragen in der Verwaltung unter "Schlüssel &
Dienste" oder in der `.env`). Ohne Token ist alles aus.

| Was passiert | Folge |
|---|---|
| in Alexa angesagt | steht hier; eine Zahl am Anfang ist die Anzahl |
| steht hier schon offen | nur verknuepft, Anzahl bleibt |
| hier abgehakt oder geloescht | in Alexa abgehakt |
| in Alexa abgehakt oder geloescht | hier abgehakt |
| hier eingetragen | bleibt hier |

Die Regeln stehen in `dienst.gleiche_ab`. "K lachs" und "Flammkuchen (k)"
bleiben so stehen; das Kuerzel (K Kaufland, L Lidl) faellt nur weg, wenn
Angebote gesucht werden.

Ausprobieren ohne echtes Alexa: `dev/alexa_attrappe.py`.

## Ausrollen

```bash
homepi deploy -s einkaufsliste
```

Danach erscheint die Kachel auf der Startseite - ohne Frontend-Aenderung.
