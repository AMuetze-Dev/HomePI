-- Quiz: Joker gibt es fuer alle von Beginn an - oder nur zum Verdienen.
-- Und die Leitung schaltet um, was die Anzeigetafel zeigt.
--
-- Neue Spalte an einer Tabelle, die schon laeuft - das kann
-- `homepi schema anlegen` nicht. Die neue Tabelle quiz_jokergaben legt es
-- dagegen selbst an. Bisherige Joker bleiben, was sie waren: fuer alle.
--
-- Reihenfolge auf dem Pi: erst diese Datei, dann `homepi schema anlegen`.
--
--   docker exec -i postgres psql -U app -d app -v ON_ERROR_STOP=1 \
--     -f - < scripts/migrationen/2026-11-29-quiz-joker-verdienen-tafel.sql

BEGIN;

ALTER TABLE quiz_rundenjoker
    ADD COLUMN IF NOT EXISTS start boolean NOT NULL DEFAULT true;

ALTER TABLE quiz_einstellungen
    ADD COLUMN IF NOT EXISTS tafel varchar(12) NOT NULL DEFAULT 'live';

COMMIT;
