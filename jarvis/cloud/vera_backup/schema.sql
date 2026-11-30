-- Vera's cloud backup (30 Nov 2026): the reserve of Vera-checked emails, and the PC's heartbeat.
CREATE TABLE IF NOT EXISTS queue (
  id TEXT PRIMARY KEY,
  day TEXT NOT NULL,            -- the UK date it may be sent on
  kind TEXT NOT NULL,           -- 'first email' or 'follow-up'
  to_addr TEXT NOT NULL,
  from_addr TEXT NOT NULL,
  from_name TEXT,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  lead TEXT,
  lead_json TEXT,
  state TEXT NOT NULL DEFAULT 'ready',   -- ready, claimed, sent, cancelled
  claimed_by TEXT,
  claimed_at INTEGER,
  sent_by TEXT,
  sent_at INTEGER,
  sent_day TEXT,
  recorded INTEGER NOT NULL DEFAULT 0,   -- HQ has written it into its own records
  error TEXT,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS queue_ready ON queue (state, day, kind, created_at);
CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT);
