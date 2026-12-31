#!/usr/bin/env bash
# Auf dem Pi: den Anwendungs-Stack auf den Stand von develop bringen.
#
# Wird von scripts/ausrollen.ps1 per ssh aufgerufen, NACH einem
# "git pull --ff-only" - so laeuft immer die neueste Fassung dieses Skripts.
# Von Hand geht es genauso:
#
#   cd ~/homelab && git pull --ff-only && bash scripts/pi-ausrollen.sh
#
# Was es tut: sichern, Images ziehen, fehlende Tabellen anlegen, Container
# ersetzen, auf ein gesundes Gateway warten, den Zustand zeigen.
#
# Was es NICHT tut: Migrationen aus scripts/migrationen/ einspielen. Die
# brauchen manchmal eine Entscheidung (etwa welches Konto etwas bekommt) und
# sind nicht zurueckzunehmen. Neue Dateien dort werden genannt, samt Befehl.
# Fehlt der Datenbank eine Spalte, haelt das Skript VOR dem Ersetzen an.
#
# Argumente: die Namen neuer Migrationsdateien, die ausrollen.ps1 gefunden hat.

set -euo pipefail
cd "$(dirname "$0")/.."

schritt() { printf '\n==> %s\n' "$*"; }

migrationen_nennen() {
    [ "$#" -gt 0 ] || return 0
    schritt "Von Hand einspielen - neue Migrationen"
    for datei in "$@"; do
        echo "    $datei"
        echo "      Kopf lesen, dann:"
        echo "      docker exec -i postgres psql -U app -d app -v ON_ERROR_STOP=1 -f - < $datei"
    done
}

schritt "Sichern"
make backup

# Die Tabellen kommen in deploy-apps VOR den neuen Containern: In Produktion
# legt das Gateway selbst keine an (DB_SCHEMA_ANLEGEN=false), und ohne sie
# wird es nie gesund.
schritt "Images ziehen, Tabellen anlegen, Container ersetzen"
if ! make deploy-apps; then
    migrationen_nennen "$@"
    schritt "Abgebrochen - der Grund steht oben. Was gerade laeuft:"
    docker ps --filter name=gateway --filter name=web --format '    {{.Names}}  {{.Status}}'
    echo "    Fehlen Spalten: Migration aus scripts/migrationen/ einspielen, dann noch einmal."
    exit 1
fi

schritt "Warten, bis das Gateway gesund ist"
for _ in $(seq 1 40); do
    zustand=$(docker inspect -f '{{.State.Health.Status}}' gateway 2>/dev/null || echo fehlt)
    [ "$zustand" = "healthy" ] && break
    sleep 3
done
echo "    gateway: $zustand"

schritt "Zustand"
docker exec gateway python -c \
    "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"
docker ps --filter name=gateway --filter name=web --format '    {{.Names}}  {{.Status}}'

migrationen_nennen "$@"

echo
echo "Fertig."
