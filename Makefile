SHELL   := /bin/bash
# $(CURDIR) und nicht $(shell pwd): unter Git Bash liefert pwd "/d/...", und
# diesen Pfad versteht docker.exe nicht, sobald die Umschreibung unten aus ist.
ROOT    := $(CURDIR)

# Git Bash unter Windows schreibt jedes Argument und jede Variable, die mit /
# beginnt, in einen Windows-Pfad um: aus VITE_API_URL=/api wird
# "C:/Program Files/Git/api" im Bundle, aus "docker exec -w /app" ein Pfad,
# den der Container nicht kennt. Unter Linux bedeutet die Variable nichts.
export MSYS_NO_PATHCONV := 1
ENVFILE := $(ROOT)/.env
DC       = docker compose --env-file $(ENVFILE)
STACKS  := core dns data home apps

# Nur die wenigen Werte lesen, die make selbst braucht. Ein "include .env"
# waere anfaellig: Passwoerter mit $ oder # bringen make durcheinander.
getenv    = $(shell sed -n 's/^$(1)=//p' $(ENVFILE) | head -1 | tr -d "'\"")
PI_IP    := $(call getenv,PI_IP)
DOMAIN   := $(call getenv,DOMAIN)
APP_PW   := $(call getenv,APP_DB_PASSWORD)

.DEFAULT_GOAL := help

## help: diese Uebersicht
help:
	@grep -E '^## ' $(MAKEFILE_LIST) | sed 's/## /  make /' | column -t -s ':'

# ---------------------------------------------------------------- Lifecycle

## up: alle Stacks starten (Reihenfolge beachtet Abhaengigkeiten)
up: render up-core up-dns up-data up-home up-media up-apps

## up-core: Traefik, Dozzle, Uptime-Kuma
up-core: render
	$(DC) -f stacks/core/docker-compose.yml up -d

## up-dns: Pi-hole
up-dns:
	$(DC) -f stacks/dns/docker-compose.yml up -d

## up-data: Postgres, pgAdmin, Redis
up-data:
	$(DC) -f stacks/data/docker-compose.yml up -d

## up-home: Home Assistant, Mosquitto
up-home:
	$(DC) -f stacks/home/docker-compose.yml up -d

## up-media: Jellyfin - die Mediathek im eigenen Netz
up-media: render
	$(DC) -f stacks/media/docker-compose.yml up -d

## up-apps: Python-Backend + React-Frontend
up-apps:
	$(DC) -f stacks/apps/docker-compose.yml up -d

## down: alles stoppen (Daten bleiben erhalten)
down:
	@for s in $(STACKS); do $(DC) -f stacks/$$s/docker-compose.yml down; done

## funnel: Website und API ueber Tailscale Funnel ins Internet (einmalig)
funnel:
	@./scripts/50-tailscale-funnel.sh

## render: core/dynamic/*.tmpl mit Werten aus .env rendern
render:
	@./scripts/40-render-config.sh

# ---------------------------------------------------------------- Deployment

## schema-apps: fehlende Tabellen anlegen, mit dem gezogenen Image
# In einem Wegwerfcontainer, damit es VOR dem Ersetzen geht: Ein Gateway, dem
# eine Tabelle fehlt, wird nie gesund, und dann bricht "up" ab, weil der
# Pruefdienst auf ein gesundes Gateway wartet. Ohne Traefik-Label, sonst
# bekaeme der Wegwerfcontainer Anfragen. Fehlt eine SPALTE, endet der Befehl
# mit Fehler - dann laeuft die alte Fassung weiter, bis migriert ist.
schema-apps:
	$(DC) -f stacks/apps/docker-compose.yml run --rm -T --no-deps --label traefik.enable=false gateway homepi schema anlegen < /dev/null

## deploy-apps: neue Images ziehen, Tabellen anlegen, Container ersetzen
deploy-apps:
	$(DC) -f stacks/apps/docker-compose.yml pull
	@$(MAKE) --no-print-directory schema-apps
	$(DC) -f stacks/apps/docker-compose.yml up -d --remove-orphans
	@docker image prune -f

## pull: Images aller Stacks aktualisieren (ohne Neustart)
pull:
	@for s in $(STACKS); do $(DC) -f stacks/$$s/docker-compose.yml pull; done

## update: Backup, dann alle Images aktualisieren und neu starten
update: backup pull up
	@docker image prune -af

# ---------------------------------------------------------------- Betrieb

## ps: Zustand aller Container
ps:
	@docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

## logs: Logs eines Containers folgen, z.B. make logs C=traefik
logs:
	@docker logs -f --tail 100 $(C)

## stats: RAM- und CPU-Verbrauch
stats:
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'

## psql: psql-Shell in der App-Datenbank
psql:
	@docker exec -it -e PGPASSWORD=app homepi-dev-postgres psql -U app -d app

## pg-tunnel: Befehl fuer den SSH-Tunnel vom Desktop ausgeben
pg-tunnel:
	@echo "Auf dem Desktop ausfuehren, dann auf localhost:5432 verbinden:"
	@echo "  ssh -N -L 5432:127.0.0.1:5432 $(USER)@$(PI_IP)"

## backup: Postgres-Dump + Konfigurationen sichern
backup:
	@./scripts/backup.sh

## check: NVMe, PCIe-Geschwindigkeit, Temperatur, Throttling
check:
	@./scripts/check-nvme.sh

## verify: Konfiguration aller Stacks validieren, ohne etwas zu starten
verify:
	@for s in $(STACKS); do \
		echo "--- $$s"; \
		$(DC) -f stacks/$$s/docker-compose.yml config -q && echo "    ok"; \
	done

## cert: Status des Wildcard-Zertifikats anzeigen
cert:
	@echo | openssl s_client -connect $(PI_IP):443 -servername traefik.$(DOMAIN) 2>/dev/null \
		| openssl x509 -noout -subject -issuer -dates

# ---------------------------------------------------------------- Entwicklung
WEB    := services/web
# Die Integrationstests laufen gegen die Datenbank der Dev-Umgebung -
# aber gegen "test", nicht gegen "app": sie legen Tabellen an und loeschen sie wieder.
# Ueber HOMEPI_TEST_DATABASE_URL, nicht ueber DATABASE_URL: so kann daneben
# die Arbeitsdatenbank gesetzt sein, ohne dass ein Testlauf sie trifft.
#
# "test" ist dabei nur die Vorlage. Das pytest-Plugin legt beim Start jedes
# Laufs eine eigene Datenbank an ("<projekt>_test") und wirft sie am Ende
# wieder weg - damit sieht kein Lauf, was der vorige hinterlassen hat.
TESTDB := postgresql+asyncpg://app:app@127.0.0.1:15432/test

# Alle Python-Projekte. Artefakte per Glob, wie in der CI: Ein neues unter
# modules/ wird damit ab dem ersten Commit lokal mitgeprueft. Mit fester
# Liste blieb es unbemerkt draussen - die CI pruefte es, make test nicht.
PY_PROJEKTE := packages/homepi-core $(patsubst %/pyproject.toml,%,$(sort $(wildcard modules/*/pyproject.toml))) services/gateway services/pruefdienst

## test: alles pruefen, was die CI auch prueft
test: test-infra test-python test-web

## lint-ci: GitHub-Workflows pruefen, bevor sie einen Lauf kosten
lint-ci:
	docker run --rm -v "$(CURDIR):/repo" -w /repo rhysd/actionlint:latest -color

## test-infra: Shell-Skripte und Compose-Dateien validieren
test-infra: render verify lint-ci
	@shellcheck --severity=warning scripts/*.sh stacks/data/initdb/*.sh 		&& echo "shellcheck ok"

## test-python: Format, Lint, Typen und Tests aller drei Python-Projekte
test-python:
	@for p in $(PY_PROJEKTE); do 		echo "=== $$p"; 		( cd $$p 		  && uv run ruff format --check . 		  && uv run ruff check . 		  && uv run mypy 		  && HOMEPI_TEST_DATABASE_URL=$(TESTDB) uv run pytest -m 'not smoke' --cov --cov-report=term ) 		|| exit 1; 	done

## test-web: Format, Lint, Typen und Tests des Frontends
test-web:
	cd $(WEB) && npx prettier --check src e2e pruefungen kompat *.ts *.js
	cd $(WEB) && npx eslint .
	cd $(WEB) && npm run typecheck
	cd $(WEB) && npm run test:coverage

## tdd-api: pytest im Watch-Modus (Verzeichnis ueber P=..., Standard: haushaltsbuch)
tdd-api:
	cd $(or $(P),modules/haushaltsbuch) && uv run ptw . --now

## tdd-web: vitest im Watch-Modus; mit N=<modul> nur dessen Oberflaeche
tdd-web:
	cd $(WEB) && npm run test:watch -- $(if $(N),src/module/$(N),)

## modul: zeigt beide Haelften eines Artefakts, z.B. make modul N=haushaltsbuch
modul:
	@test -n "$(N)" || { echo "Aufruf: make modul N=<name>"; exit 1; }
	@echo "Backend   modules/$(N)/"
	@ls modules/$(N)/src/homepi_*/ 2>/dev/null | sed 's/^/            /' || echo "            fehlt"
	@echo "Frontend  $(WEB)/src/module/$(N)/"
	@ls $(WEB)/src/module/$(N)/ 2>/dev/null | sed 's/^/            /' || echo "            keine eigene Oberflaeche"
	@echo "Register  $$(grep -c '\"$(N)\"' $(WEB)/src/module/register.ts) Eintrag/Eintraege"

## test-modul: ein Artefakt vollstaendig pruefen, beide Haelften
test-modul:
	@test -n "$(N)" || { echo "Aufruf: make test-modul N=<name>"; exit 1; }
	cd modules/$(N) && uv run ruff format --check .
	cd modules/$(N) && uv run ruff check .
	cd modules/$(N) && uv run mypy
	cd modules/$(N) && HOMEPI_TEST_DATABASE_URL=$(TESTDB) uv run pytest -m 'not smoke' --cov
	@test -d $(WEB)/src/module/$(N) || { echo "(keine eigene Oberflaeche)"; exit 0; }
	cd $(WEB) && npx vitest run src/module/$(N)

## fmt: Quellcode formatieren und automatisch behebbare Funde beheben
fmt:
	@for p in $(PY_PROJEKTE); do 		( cd $$p && uv run ruff format . && uv run ruff check --fix . ); 	done
	cd $(WEB) && npm run format && npm run lint:fix

## install: Entwicklungsabhaengigkeiten aller Projekte einrichten
install:
	@for p in $(PY_PROJEKTE); do 		echo "=== $$p"; ( cd $$p && uv sync --all-extras ) || exit 1; 	done
	cd $(WEB) && npm ci

# ---------------------------------------------------------------- Entwicklung (lokal)
DEV := docker compose -f compose.dev.yml

## artefakt: neues Artefakt anlegen, z.B. make artefakt N=messwerte
artefakt:
	@test -n "$(N)" || { echo "Aufruf: make artefakt N=<name> [T=\"Titel\"]"; exit 1; }
	uv run --project packages/homepi-core homepi new $(N) $(if $(T),--titel "$(T)",)

## dev: lokale Umgebung starten; mit N=<modul> nur dieses Artefakt laden
dev:
	HOMEPI_MODULE=$(N) $(DEV) up -d --build
	@test -z "$(N)" || echo "  Nur geladen: $(N)"
	@echo
	@echo "  Frontend  http://localhost:5173"
	@echo "  API       http://localhost:18000/docs"
	@echo "  Postgres  localhost:15432  (app/app/app, Testdatenbank: test)"

## dev-stop: lokale Umgebung stoppen (Daten bleiben)
dev-stop:
	$(DEV) down

## dev-reset: lokale Umgebung samt Datenbank wegwerfen
dev-reset:
	$(DEV) down -v

## dev-logs: Logs der lokalen Umgebung folgen
dev-logs:
	$(DEV) logs -f

## dev-ps: Zustand der lokalen Container
dev-ps:
	$(DEV) ps

## quiz-probe: ein Quizabend mit vier Fenstern und Bots, mit Bildprotokoll
#
# Gegen die laufende Umgebung (make dev), ohne Konto. Weitere Optionen mit
# A="--schritt --teams", eine andere Adresse mit URL=...
quiz-probe:
	cd $(WEB) && npm run probe:quiz -- --url $(or $(URL),http://localhost:5173) $(A)

## e2e: Oberflaechentests gegen eine EIGENE, frische Umgebung
#
# Eigene Datenbank, eigene Ports, eigener Projektname: die Tests legen Konten
# an und loeschen sie wieder, und das darf niemals die Umgebung treffen, in
# der gerade jemand arbeitet. Am Ende wird sie samt Volume weggeworfen, damit
# der naechste Lauf wieder bei der Ersteinrichtung beginnt.
E2E_WEB_PORT ?= 5273
E2E_API_PORT ?= 18100
E2E_DB_PORT ?= 15532
#: Das Passwort des Dienstkontos. Nur fuer Entwicklung und Tests - in
#: Produktion kommt es aus einem Secret.
PRUEFDIENST_PW ?= nur-zum-durchklicken-im-eigenen-netz
#: Der Port der Entwicklungsumgebung. Dieselbe Vorgabe wie in
#: compose.dev.yml -- wer dort umstellt, stellt hier mit um.
DEV_API_PORT ?= 18000
#: **Nie DFBnet.** Die Oberflaechentests melden sich mit erfundenen
#: Zugangsdaten an und fordern Laeufe an. Mit dem echten Leser faehrt
#: dabei ein Browser zum Verband -- mit Daten, die dort niemandem
#: gehoeren. Hier ausdruecklich gesetzt und nicht dem Standard
#: ueberlassen: eine .env in diesem Verzeichnis gilt fuer *jedes*
#: compose-Projekt daraus, auch fuer dieses.
#: OHNE DEV_WEB_PORT, und das ist Absicht: die Oberflaeche kommt hier nicht
#: aus dem Compose-Projekt. Sie laeuft als "vite preview" auf dem gebauten
#: Bundle, gestartet von Playwright selbst (playwright.config.ts). Der
#: Entwicklungsserver uebersetzt beim ersten Aufruf, und das waechst mit jedem
#: Artefakt -- auf einem ausgelasteten CI-Runner hat es die Tests gekippt,
#: bevor einer von ihnen etwas geprueft hatte.
E2E := DEV_PROJEKT=homepi-e2e DEV_API_PORT=$(E2E_API_PORT) DEV_DB_PORT=$(E2E_DB_PORT) PRUEFDIENST_LESER=demo docker compose -f compose.dev.yml

#: Welche Reisen laufen. Einzeln aufrufbar (`make e2e E2E_SPECS=staffelpilot`),
#: damit die CI sie auf getrennte Laeufe verteilen kann: ein roter Weg eines
#: Artefakts soll dort als dieses Artefakt erscheinen und nicht als
#: "Oberflaechentests kaputt" -- und er soll die anderen nicht mitnehmen.
E2E_SPECS ?= weg einrichtung staffelpilot quiz quizabend spieleabend gestaltung

# Jede Reise braucht eine **frische** Installation: die eine richtet die
# Anlage ein, die zweite geht den Weg durch die Einrichtung des Artefakts,
# die dritte bedient es. Sie koennen sich also keine Datenbank teilen --
# deshalb je ein eigener Durchgang.
#
# Gebaut wird einmal vorweg und nicht je Durchgang: es ist dreimal dasselbe
# Bundle.
e2e: e2e-bauen
	@for spec in $(E2E_SPECS); do \
	  echo "=== $$spec"; \
	  $(MAKE) --no-print-directory e2e-hoch || exit 1; \
	  ( cd $(WEB) && E2E_URL=http://127.0.0.1:$(E2E_WEB_PORT) \
	      E2E_API_URL=http://127.0.0.1:$(E2E_API_PORT) \
	      VITE_PROXY_TARGET=http://127.0.0.1:$(E2E_API_PORT) \
	      E2E_EINRICHTUNGSTOKEN="$$(cd ../.. && $(MAKE) --no-print-directory e2e-token)" \
	      npx playwright test "$$spec\.spec\.ts" ); \
	  ergebnis=$$?; \
	  $(MAKE) --no-print-directory e2e-runter; \
	  [ $$ergebnis -eq 0 ] || exit $$ergebnis; \
	done

## e2e-bauen: das Bundle, gegen das die Oberflaechentests laufen
#
# VITE_API_URL=/api wie in compose.dev.yml: die Anfragen gehen an den Proxy
# der Vorschau, der sie an das Gateway der Testumgebung weiterreicht. Ohne
# diese Variable stuende im Bundle ein leerer Pfad, und die Oberflaeche fragte
# sich selbst nach "/module".
e2e-bauen:
	cd $(WEB) && VITE_API_URL=/api npm run build

## e2e-hoch: die Testumgebung starten, mit frischer Datenbank
#
# Nur das Backend: postgres, gateway, pruefdienst. Der Web-Container bleibt
# aus -- er wuerde den Port der Vorschau belegen und waere ohnehin der falsche
# Server (siehe E2E oben).
e2e-hoch:
	-@$(E2E) down -v >/dev/null 2>&1
	$(E2E) up -d --build --wait --wait-timeout 300 postgres gateway pruefdienst
	@# Der Pruefdienst braucht ein Konto. Die Oberflaechentests gehen sonst
	@# bis zum Prueflauf und warten dort auf einen Dienst, der nicht darf.
	@#
	@# Nur 'staffelpilot', nicht 'verwaltung': ein Verwalter fuer die
	@# Verwaltung waere ein Administrator, und dann gilt die Installation
	@# als eingerichtet - die Wache der Oberflaechentests bricht dann ab.
	$(E2E) exec -T -w /app/services/gateway gateway sh -c "printf '%s' '$(PRUEFDIENST_PW)' | uv run homepi benutzer anlegen pruefdienst --artefakt staffelpilot --rolle verwalter --passwort-stdin"
	$(E2E) restart pruefdienst

## e2e-token: Einrichtungstoken der Testumgebung ausgeben
e2e-token:
	@$(E2E) logs gateway 2>/dev/null | grep "Einrichtungstoken:" | tail -1 | sed 's/.*Einrichtungstoken:[[:space:]]*//' | tr -d '\r\n'

## e2e-runter: die Testumgebung samt Datenbank wegwerfen
e2e-runter:
	$(E2E) down -v

## dev-testkonto: Konto zum Durchklicken anlegen, mit Recht auf JEDEM Artefakt
#
# Seit jedes Artefakt ein Recht verlangt, sieht ein frisches Konto nichts.
# Wer die Oberflaeche pruefen will, muesste sonst nach jedem Zuruecksetzen
# erst ein Konto anlegen und dann jedes Recht einzeln vergeben.
# Mit N=<name> ein anderes Konto, mit R=<rolle> eine andere Rolle.
dev-testkonto:
	$(DEV) exec -T -w /app/services/gateway gateway uv run homepi benutzer testkonto $(or $(N),tester) $(if $(R),--rolle $(R),)

## dev-pruefdienst: Konto fuer den Pruefdienst, damit er arbeiten kann
#
# Er ist ein Benutzer wie jeder andere und braucht deshalb eines. Ohne
# das Konto laeuft der Container und kommt an kein Artefakt.
dev-pruefdienst:
	$(DEV) exec -T -w /app/services/gateway gateway sh -c "printf '%s' '$(PRUEFDIENST_PW)' | uv run homepi benutzer anlegen pruefdienst --artefakt staffelpilot --rolle verwalter --passwort-stdin" || true
	$(DEV) exec -T -w /app/services/gateway gateway uv run homepi benutzer recht pruefdienst schiedsrichter verwalter
	$(DEV) exec -T -w /app/services/gateway gateway uv run homepi benutzer recht pruefdienst spielrecht verwalter
	$(DEV) restart pruefdienst

## pruefdienst-zusehen: den Pruefdienst hier laufen lassen, mit sichtbarem Browser
#
# Im Container gibt es keinen Bildschirm - wer dem Prueflauf zusehen will,
# laesst ihn auf diesem Rechner laufen. Der Container wird dafuer angehalten:
# es gibt genau eine DFBnet-Sitzung, und zwei Dienste wuerden sich um jeden
# Auftrag streiten.
#
#   make pruefdienst-zusehen            # Beispieldaten, kein Browser
#   make pruefdienst-zusehen L=dfbnet   # echter, sichtbarer Browser
pruefdienst-zusehen:
	-$(DEV) stop pruefdienst
	cd services/pruefdienst && \
	  HOMEPI_URL=http://127.0.0.1:$(DEV_API_PORT) \
	  PRUEFDIENST_BENUTZER=pruefdienst \
	  PRUEFDIENST_PASSWORT='$(PRUEFDIENST_PW)' \
	  PRUEFDIENST_LESER=$(or $(L),demo) \
	  PRUEFDIENST_BROWSER_SICHTBAR=1 \
	  PRUEFDIENST_DARF_SCHREIBEN=$(or $(W),0) \
	  PRUEFDIENST_REGELN=$(CURDIR)/.dev-regeln \
	  LOG_LEVEL=info \
	  uv run python -m homepi_pruefdienst

## smoke: Rauchtests gegen die laufende lokale Umgebung
# Die Tests, die GET /module auswerten, brauchen ein Konto - ohne Anmeldung ist
# die Liste berechtigterweise leer. Setze HOMEPI_SMOKE_BENUTZER und
# HOMEPI_SMOKE_PASSWORT, sonst ueberspringen sie sich.
smoke:
	cd services/gateway && uv run pytest -m smoke -v

.PHONY: artefakt backup cert check deploy-apps dev dev-logs dev-ps dev-reset dev-stop dev-testkonto down e2e e2e-bauen e2e-hoch e2e-runter e2e-token fmt funnel help install lint-ci logs modul pg-tunnel ps psql pull quiz-probe render schema-apps smoke stats tdd-api tdd-web test test-infra test-modul test-python test-web up up-apps up-core up-data up-dns up-home update verify
