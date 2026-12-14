-- The lease and retry deadline must survive Worker restarts. HTTP refreshes
-- never update the clock row, so requests cannot impersonate a native tick.
CREATE TABLE update_activity (
  channel TEXT PRIMARY KEY CHECK(channel IN ('clock','ranks','sources')),
  started INTEGER NOT NULL,
  finished INTEGER,
  run_after INTEGER NOT NULL DEFAULT 0,
  retries INTEGER NOT NULL DEFAULT 0,
  retry_at INTEGER,
  result TEXT
);
