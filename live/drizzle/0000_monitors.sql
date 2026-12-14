CREATE TABLE targets (
  id TEXT PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  active INTEGER NOT NULL DEFAULT 0,
  next_at INTEGER NOT NULL DEFAULT 0,
  lease_until INTEGER NOT NULL DEFAULT 0
);
--> statement-breakpoint
CREATE TABLE observations (
  target_id TEXT NOT NULL REFERENCES targets(id),
  measured_at INTEGER NOT NULL,
  http_status INTEGER,
  latency_ms REAL,
  reachable INTEGER NOT NULL,
  okay INTEGER NOT NULL,
  region TEXT,
  source TEXT NOT NULL CHECK (source IN ('manual', 'scheduled')),
  PRIMARY KEY (target_id, measured_at)
);
--> statement-breakpoint
CREATE TABLE request_budget (
  bucket TEXT PRIMARY KEY,
  expires_at INTEGER NOT NULL,
  count INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX targets_due ON targets(active, next_at);
