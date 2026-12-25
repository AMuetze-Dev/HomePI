# homepi-spiele

Brettspiele zu zweit: jeder sein Handy, der Fernseher zeigt das Feld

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
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m ''
```

## Ausrollen

```bash
homepi deploy -s spiele
```

Vorher die Tabellen `spiele_tische` und `spiele_partien` anlegen
(`homepi schema anlegen`). Die Kachel sieht danach jeder - das Artefakt ist
oeffentlich, gespielt wird ohne Konto.
