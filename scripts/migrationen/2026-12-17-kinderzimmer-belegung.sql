-- Kinderzimmer: Belegungen vom Elternpult kommen als Ereignis an.
--
-- Das Ereignis "belegung" nennt die Aufnahme, die am Pult auf einen Knopf
-- gelegt wurde. Neue Spalte an einer Tabelle, die schon laeuft - das kann
-- `homepi schema anlegen` nicht. Ohne Fremdschluessel: das Protokoll bleibt,
-- auch wenn die Aufnahme geloescht wird.
--
-- Die Stimme je Knopf (Spiel "Vertraute Stimmen") liegt in den Einstellungen,
-- einer JSON-Spalte, und braucht keine Migration.
--
--   docker exec -i postgres psql -U app -d app -v ON_ERROR_STOP=1 \
--     -f - < scripts/migrationen/2026-12-17-kinderzimmer-belegung.sql

BEGIN;

ALTER TABLE kinderzimmer_ereignisse
    ADD COLUMN IF NOT EXISTS aufnahme uuid;

COMMIT;
