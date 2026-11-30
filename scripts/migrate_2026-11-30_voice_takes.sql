-- The voice check's takes move into Health (2026-11-30; the owner: "bring this
-- into Health and use the same Supabase", then "start step 2"). Until now the
-- voice app kept its sessions in its own Supabase project and kept no sound.
--
-- PASTE THIS INTO THE SUPABASE SQL EDITOR BEFORE THE PUSH THAT REGISTERS THIS
-- TABLE. The engine rebuilds its local copy from every table it knows at each
-- start, so a registered table that Supabase lacks stops that rebuild.
--
-- Safe to run twice: it only creates, and it never drops or changes a table
-- that exists. Do NOT paste services/datastore_schema_postgres.sql instead:
-- it opens with DROP TABLE ... CASCADE and would empty the project.

-- One recorded take of a voice check that passed its quality check. `record`
-- is the take row as JSON: its measures, the conditions it was recorded under
-- and the versions of the code that read it. The sound is kept beside it in a
-- private Storage bucket; `audio_object` is its name there.
CREATE TABLE IF NOT EXISTS voice_takes (
    take_id           TEXT PRIMARY KEY,
    session_id        TEXT NOT NULL,
    captured_on       TEXT NOT NULL,
    captured_at       TEXT,
    kind              TEXT NOT NULL,
    language          TEXT,
    status            TEXT NOT NULL,
    analysis_version  TEXT NOT NULL,
    record            TEXT NOT NULL,
    audio_object      TEXT,
    stored_at         TEXT NOT NULL
);

-- Only the engine's server key may read or write it: row level security on,
-- and no policy for any other role. (The server key passes row level
-- security; the phone never talks to Supabase.)
ALTER TABLE voice_takes ENABLE ROW LEVEL SECURITY;

-- Check: one row, voice_takes.
SELECT table_name FROM information_schema.tables
WHERE  table_schema = 'public' AND table_name = 'voice_takes';
