DROP TABLE entries;
--> statement-breakpoint
CREATE TABLE snapshots (
  ticker TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  as_of INTEGER NOT NULL
);
--> statement-breakpoint
CREATE TABLE catalysts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic TEXT NOT NULL,
  title TEXT NOT NULL,
  source TEXT,
  url TEXT,
  published_at TEXT
);
--> statement-breakpoint
CREATE TABLE ticker_settings (
  ticker TEXT PRIMARY KEY,
  shares REAL,
  entry_price REAL,
  levels TEXT NOT NULL DEFAULT '[]'
);
--> statement-breakpoint
CREATE TABLE refresh_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at INTEGER NOT NULL,
  ok_count INTEGER NOT NULL,
  fail_count INTEGER NOT NULL,
  note TEXT
);
--> statement-breakpoint
CREATE TABLE valuations (
  ticker TEXT PRIMARY KEY,
  metric TEXT NOT NULL,
  value REAL NOT NULL,
  note TEXT,
  source_url TEXT,
  as_of TEXT
);
--> statement-breakpoint
CREATE TABLE earnings (
  ticker TEXT NOT NULL,
  event_date TEXT NOT NULL,
  label TEXT,
  PRIMARY KEY (ticker, event_date)
);
--> statement-breakpoint
CREATE TABLE major_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_date TEXT NOT NULL,
  end_date TEXT,
  label TEXT NOT NULL,
  scope TEXT NOT NULL DEFAULT 'all'
);
