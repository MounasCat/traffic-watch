CREATE TABLE dap_history (
  id INTEGER NOT NULL,
  period TEXT NOT NULL,
  hosts TEXT NOT NULL,
  PRIMARY KEY (id, period)
);
--> statement-breakpoint
CREATE INDEX dap_history_expiry ON dap_history(period);
