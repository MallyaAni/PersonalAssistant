import { integer, real, sqliteTable, text } from "drizzle-orm/sqlite-core";

// Latest computed snapshot per ticker (payload is a JSON TickerSnapshot).
export const snapshots = sqliteTable("snapshots", {
  ticker: text("ticker").primaryKey(),
  payload: text("payload").notNull(),
  asOf: integer("as_of", { mode: "timestamp_ms" }).notNull(),
});

// Sourced catalyst / earnings headlines, replaced wholesale each refresh.
export const catalysts = sqliteTable("catalysts", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  topic: text("topic").notNull(),
  title: text("title").notNull(),
  source: text("source"),
  url: text("url"),
  publishedAt: text("published_at"),
});

// User-owned levels and position context per ticker (seeded once from the
// user's stated facts, then editable in the UI; never overwritten by refresh).
export const tickerSettings = sqliteTable("ticker_settings", {
  ticker: text("ticker").primaryKey(),
  shares: real("shares"),
  entryPrice: real("entry_price"),
  levels: text("levels").notNull().default("[]"),
  // Free-text position note shown on the board's Today panel (e.g. a
  // short-puts state), with an optional show-through date (YYYY-MM-DD,
  // ET). User-owned; edited through updateSettings like the rest of the
  // row and never overwritten by refresh. null note = never set (the
  // seed may fill it once); "" = explicitly cleared.
  note: text("note"),
  noteUntil: text("note_until"),
});

// Sourced valuation multiples (right metric per name), refreshed by search.
export const valuations = sqliteTable("valuations", {
  ticker: text("ticker").primaryKey(),
  metric: text("metric").notNull(),
  value: real("value").notNull(),
  note: text("note"),
  sourceUrl: text("source_url"),
  asOf: text("as_of"),
});

// Known upcoming earnings dates (user-stated or sourced), YYYY-MM-DD in ET.
export const earnings = sqliteTable("earnings", {
  ticker: text("ticker").notNull(),
  eventDate: text("event_date").notNull(),
  label: text("label"),
});

// Major catalysts that arm the catalyst guard (elections/policy, Fed,
// CPI/jobs). end_date is the resolution date when results land after the
// event day (e.g. midterms: vote Nov 3, results Nov 4-5).
export const majorEvents = sqliteTable("major_events", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  eventDate: text("event_date").notNull(),
  endDate: text("end_date"),
  label: text("label").notNull(),
  scope: text("scope").notNull().default("all"),
});

// Latest H3 grades snapshot, read verbatim from the paper trade's
// grades.json on each refresh (payload is a JSON GradesSnapshot). The
// dashboard never computes grades — it stores and serves this snapshot.
export const gradeSnapshots = sqliteTable("grade_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  generatedAt: text("generated_at"),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest grade-marker doc, read verbatim from the paper trade's
// grade_markers_daily.json on each refresh (payload is a JSON
// GradeMarkersDoc: per-ticker Buy/Hold/Sell markers from the daily
// completed-grades sleeve, one per session from the 2022-10-03 anchor).
// The dashboard never computes markers.
export const gradeMarkerSnapshots = sqliteTable("grade_marker_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  generatedAt: text("generated_at"),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest per-name grade-action history doc, read verbatim from the paper
// trade's grade_actions_daily.json on each refresh (payload is a JSON
// GradeActionsHistoryDoc: per-ticker grade / conviction / transition
// action / occupancy action at every SESSION from the 2022-10-03
// anchor). The dashboard never computes grades — it stores this history
// and uses it only to enrich the sleeve markers with their session
// grade / conviction; since the 2026-11-11 Desk-only rework the
// history's grades are never displayed or turned into chart markers
// (chart grade markers are the DeepMatter Desk transitions).
export const gradeActionHistorySnapshots = sqliteTable("grade_action_history_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  generatedAt: text("generated_at"),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest #33 plain-hybrid (unscaled) paper track state (system of record),
// read verbatim from the challenger paper track's status.json + ledger.csv
// plus the H3 benchmark ledger on each refresh (payload is a JSON
// StrategyTrackDoc). The dashboard never computes the strategy.
export const strategyTrackSnapshots = sqliteTable("strategy_track_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest C5-V3 forward paper track state (completed DeepSeek-tone
// grades, test #47), read verbatim from the c5v3-paper-trading track's
// status.json + ledger.csv on each refresh (payload is a JSON
// C5v3TrackDoc). The dashboard never computes the track.
export const c5v3TrackSnapshots = sqliteTable("c5v3_track_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest DeepMatter (Desk) tracker snapshot doc, read verbatim from
// the tracker files (latest.json + snapshots.jsonl + baseline) on each
// refresh (payload is a JSON DeskDoc: current Desk grades per ticker,
// the Desk plan date, each name's most recent Desk grade change across
// the snapshot history, the changes in the latest snapshot vs the
// previous one, and every recorded change per ticker — the chart's
// Desk grade markers derive from those transitions). The dashboard
// never computes Desk grades.
export const deskSnapshots = sqliteTable("desk_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Latest #33 plain-hybrid PARALLEL paper track state (the continuing
// hybrid33-paper-trading track: #33 did not stop when #72 became the
// system of record on 2026-11-13 — it runs alongside, branching from
// the same $10,224.58), read verbatim from its status.json + ledger.csv
// on each refresh (payload is a JSON Hybrid33TrackDoc). The dashboard
// never computes the track.
export const hybrid33TrackSnapshots = sqliteTable("hybrid33_track_snapshots", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  payload: text("payload").notNull(),
  fetchedAt: integer("fetched_at", { mode: "timestamp_ms" }).notNull(),
});

// Branch + backtest gate (2026-12-29): every proposed live-system
// change from Claude/Buddy, pre-registered before its backtest runs
// (payload is a JSON ChangeProposal minus id). A proposal merges to
// live only after evaluateChangeGate passes and Ani approves; the
// actions enforce that order, the row is the record.
export const changeProposals = sqliteTable("change_proposals", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  branch: text("branch").notNull(),
  payload: text("payload").notNull(),
  createdAt: integer("created_at", { mode: "timestamp_ms" }).notNull(),
  updatedAt: integer("updated_at", { mode: "timestamp_ms" }).notNull(),
});

export const refreshLog = sqliteTable("refresh_log", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  at: integer("at", { mode: "timestamp_ms" }).notNull(),
  okCount: integer("ok_count").notNull(),
  failCount: integer("fail_count").notNull(),
  note: text("note"),
});
