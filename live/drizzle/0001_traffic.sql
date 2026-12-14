CREATE TABLE traffic_sites (
  host TEXT PRIMARY KEY,
  collector_id TEXT NOT NULL UNIQUE,
  proof TEXT NOT NULL,
  verified_at INTEGER
);
--> statement-breakpoint
CREATE TABLE traffic_hourly (
  host TEXT NOT NULL,
  hour INTEGER NOT NULL,
  views INTEGER NOT NULL,
  PRIMARY KEY (host, hour)
);
