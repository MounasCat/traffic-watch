CREATE TABLE tranco_history (
  domain TEXT PRIMARY KEY,
  fetched_at INTEGER NOT NULL,
  latest_date TEXT NOT NULL,
  entries TEXT NOT NULL
);
--> statement-breakpoint
CREATE INDEX tranco_history_expiry ON tranco_history (fetched_at);
