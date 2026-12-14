CREATE TABLE rank_watch (
  subscription TEXT PRIMARY KEY,
  domain TEXT NOT NULL,
  expires INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX watch_by_domain ON rank_watch(domain, expires);
--> statement-breakpoint
CREATE TABLE rank_jobs (
  domain TEXT PRIMARY KEY,
  next_refresh INTEGER NOT NULL
);
