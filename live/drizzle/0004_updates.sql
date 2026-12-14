CREATE TABLE source_jobs (
  url TEXT PRIMARY KEY,
  depth INTEGER NOT NULL,
  season INTEGER NOT NULL,
  failures INTEGER NOT NULL DEFAULT 0,
  due INTEGER NOT NULL DEFAULT 0,
  checked INTEGER,
  succeeded INTEGER,
  outcome TEXT
);
--> statement-breakpoint
CREATE INDEX source_due ON source_jobs(due);
--> statement-breakpoint
CREATE TABLE cn_extra (
  site TEXT NOT NULL,
  year INTEGER NOT NULL,
  host TEXT NOT NULL,
  name TEXT NOT NULL,
  url TEXT NOT NULL,
  pv INTEGER NOT NULL,
  uv INTEGER NOT NULL,
  posts INTEGER,
  PRIMARY KEY (site, year),
  UNIQUE (host, year),
  CHECK (pv >= uv AND uv > 0)
);
--> statement-breakpoint
CREATE TABLE dap_blocks (
  id INTEGER PRIMARY KEY,
  period TEXT NOT NULL,
  hosts TEXT NOT NULL,
  matched INTEGER NOT NULL
);
