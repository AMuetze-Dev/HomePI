-- Kinderzimmer: Plaettchen am Elternpult umstecken, Spiel "Hoer und finde".
--
-- Die Ereignisse "plaettchen" und "frage" nennen das Plaettchen (Symbol),
-- um das es geht. Neue Spalte an einer Tabelle, die schon laeuft - das kann
-- `homepi schema anlegen` nicht. Ohne Fremdschluessel: das Protokoll bleibt,
-- auch wenn das Symbol geloescht wird.
--
-- Das Lob fuer "Hoer und finde" liegt in den Einstellungen, einer JSON-
-- Spalte, und braucht keine Migration.
--
-- Folgt auf 2026-12-17-kinderzimmer-belegung.sql (lief auf "homelab" vor
-- dem Ausrollen von 425bd93).
--
--   docker exec -i postgres psql -U app -d app -v ON_ERROR_STOP=1 \
--     -f - < scripts/migrationen/2026-12-17-kinderzimmer-plaettchen.sql

BEGIN;

ALTER TABLE kinderzimmer_ereignisse
    ADD COLUMN IF NOT EXISTS symbol uuid;

COMMIT;
