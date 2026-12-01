-- The answer at the end of a voice check (2026-12-01; the owner, asked whether
-- each check should end with "Did your throat stay easy?": "Yes, add it").
--
-- PASTE THIS INTO THE SUPABASE SQL EDITOR BEFORE THE PUSH THAT REGISTERS THIS
-- TABLE. The engine rebuilds its local copy from every table it knows at each
-- start, so a registered table that Supabase lacks stops that rebuild.
--
-- Safe to run twice: it only creates, and it never drops or changes a table
-- that exists. Do NOT paste services/datastore_schema_postgres.sql instead:
-- it opens with DROP TABLE ... CASCADE and would empty the project.

-- One row per voice check: how the throat felt during it (easy,
-- slightly_tight or tight, the voice app's own three answers). A later answer
-- about the same check replaces the first. The check's recordings are in
-- voice_takes under the same session_id.
CREATE TABLE IF NOT EXISTS voice_check_answers (
    session_id        TEXT PRIMARY KEY,
    answered_on       TEXT NOT NULL,
    answered_at       TEXT,
    language          TEXT,
    throat            TEXT NOT NULL,
    answer_version    TEXT NOT NULL,
    stored_at         TEXT NOT NULL
);

-- Only the engine's server key may read or write it: row level security on,
-- and no policy for any other role. (The server key passes row level
-- security; the phone never talks to Supabase.)
ALTER TABLE voice_check_answers ENABLE ROW LEVEL SECURITY;

-- Check: one row, voice_check_answers.
SELECT table_name FROM information_schema.tables
WHERE  table_schema = 'public' AND table_name = 'voice_check_answers';
