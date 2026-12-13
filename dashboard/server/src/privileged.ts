// Host-side handlers for capabilities the sandboxed action worker cannot
// do itself: read the H3 paper trade's grades snapshot and grade-marker
// file from the goals workspace — files outside this artifact's directory.
//
// The dashboard NEVER computes grades. The paper trade's own grading job
// (H2 equal-weight, no-sentiment replication: fundamental / technical /
// value / rotation analysts, value weight 1, veto on) writes grades.json
// on weekdays at ~07:39 and ~19:39 ET, just before this dashboard's
// 8am / 8pm refreshes. The refresh reads the file through this handler
// and stores the parsed payload; getDashboard serves the stored copy.

import { readFile } from "node:fs/promises";
import { definePrivilegedContracts, definePrivilegedHandlers, z } from "@hatch/space-sdk";

const GRADES_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grades.json";

// The DAILY grade-marker file (since Ani's 2026-11-10 directive that
// live grading is daily): per-ticker Buy/Hold/Sell markers from the
// daily completed-grades (C5-V3, DeepSeek tone) sleeve simulated over
// every session from the 2022-10-03 anchor — Buy = position opened at a
// session (graded A/A+), Hold = still held while still graded A/A+ at
// sessions where the held name's grade letter changes, Sell = FULL exit
// (grade below A, shares to 0); Trim never fires under the flat sizing.
// Written by the same grading job that writes grades.json (~07:39 /
// ~19:39 ET weekdays), after the reset files. The reset-era
// grade_markers.json remains on disk as the record but is no longer
// served. The dashboard reads this file verbatim and never computes
// markers.
const GRADE_MARKERS_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grade_markers_daily.json";

// The DAILY per-name grade-action history: for every ticker, one row
// per SESSION from the 2022-10-03 anchor with the grade, conviction,
// transition action, occupancy action and Adj Close, point-in-time —
// the same row semantics as the reset actions file, at daily cadence.
// Written alongside grade_markers_daily.json. The dashboard reads it
// verbatim and derives only the chart's per-name streak arrows from
// its occupancy actions — it never computes a grade.
const GRADE_ACTIONS_HISTORY_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grade_actions_daily.json";

// The live system of record, run forward as a paper track on this
// challenger track since 2026-11-09: test #72, the subsector rotation
// (Builders / Chips / Memory by trailing-20d strength), adopted by Ani
// 2026-11-12 as system of record from the Nov 13, 2026 session — the
// track previously ran test #35 (vol-scaled, Nov 10–11) and test #33
// (plain hybrid, Nov 12); one continuous ledger across the switches.
// Its job writes status.json and ledger.csv in the
// challenger-paper-trading folder (weekdays ~16:05 ET); the
// dashboard's 8am/8pm refreshes read both verbatim, exactly as the
// H3 grades snapshot is read. The dashboard never computes the strategy.
const CHALLENGER_STATUS_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/challenger-paper-trading/status.json";
const CHALLENGER_LEDGER_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/challenger-paper-trading/ledger.csv";

// The continuing #33 plain-hybrid paper track: #33 did NOT stop when
// #72 became the system of record — per Ani's direction (2026-11-12)
// it runs in parallel from the Nov 13, 2026 session, branching from
// the same $10,224.58 the challenger track held at the switch. Its
// job writes status.json and ledger.csv in the
// hybrid33-paper-trading folder; read verbatim exactly as the
// challenger track is read. The dashboard never computes the track.
const HYBRID33_STATUS_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/hybrid33-paper-trading/status.json";
const HYBRID33_LEDGER_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/hybrid33-paper-trading/ledger.csv";

// The demoted H3 paper trade's ledger — read only for the benchmark line
// on the tracker chart (its total_value series). The H3 system is a
// benchmark now, not the live strategy.
const H3_LEDGER_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/ledger.csv";

// The C5-V3 forward paper track (test #47, adopted 2026-11-10): the
// completed-grades (DeepSeek tone) system run forward from the
// 2026-11-24 reset. Its job writes status.json and ledger.csv in the
// c5v3-paper-trading folder; the dashboard's 8am/8pm refreshes read both
// verbatim, exactly as the challenger track is read. The dashboard
// never computes the track.
const C5V3_STATUS_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/c5v3-paper-trading/status.json";
const C5V3_LEDGER_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/c5v3-paper-trading/ledger.csv";

// The DeepMatter (Desk) grade tracker, maintained by the
// deepmatter-grade-change-tracker cron: forward snapshots of the
// Desk's CURRENT grades for 32 tracked names, captured each weekday
// evening. latest.json is the newest snapshot; snapshots.jsonl is the
// appended history (one snapshot per line); the baseline file is the
// first snapshot (2026-11-11). The dashboard reads all three verbatim
// on the same refresh path as grades.json — it never scrapes the Desk
// site and never computes Desk grades.
// The stock system's per-ticker earnings dates (via yfinance),
// maintained by fetch_earnings_dates.py in the same goal workspace:
// { "<TICKER>": { "dates": ["YYYY-MM-DD", ...], "error": ... } } with
// past and future report dates. The dashboard mirrors each watchlist
// name's NEXT date into its earnings table — the table previously
// held only a one-time seed, so the Catalysts strip went empty once
// that date passed even though this file carries the dates.
const EARNINGS_DATES_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/earnings_dates.json";

// The live system's zones/trendlines file of record: per-ticker
// support/resistance zones (daily zones from FULL available history;
// weekly/monthly zones from those timeframes' own bars), trendlines
// with active/broken status, the latest close, EMA21 and weekly-trend
// context — built by build_zones_trendlines.py in the same goal
// workspace. Ani's level-provenance rule (2026-11-18) is that zone
// values are read fresh from this file, never recomputed from a
// shorter window or quoted from memory: the dashboard's own stored
// bars are capped at ~260 sessions, so its locally computed clusters
// and touch counts CANNOT match the file's full-history zones. The
// chart therefore reads this file verbatim (2026-12-06 chart rebuild);
// the dashboard never recomputes a zone the file carries.
const ZONES_TRENDLINES_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/zones_trendlines.json";

// The overnight price writer's latest BOATS reads, written by a
// separate overnight price job in the same goal workspace:
// { "<TICKER>": { price, pct_vs_prior_close, read_at_et,
// session: "overnight" } }. Since Ani's 2026-12-06 directive ("does
// dashboard show sunday prices? it should work like the market never
// closes") this file is the dashboard's ONLY overnight-session
// source: during the Sun–Thu 20:00–04:00 ET session each name's
// extended-hours line comes from its entry here, and a missing file
// (or a missing / out-of-session entry) means NO overnight line —
// never an invented price. Read fresh on every refreshPrices poll
// and full refresh that lands in the overnight session.
const OVERNIGHT_PRICES_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight-prices.json";

// The holdings file of record (Ani's positions source since 2026-12-01):
// { "tickers": { "<TICKER>": "<position note>", ... } }, maintained the
// same day any trade is announced or confirmed. The dashboard reads it
// only for the held SET — the ticker keys — which gates the live
// decision strip on a name's detail view (2026-12-06: "ensure the
// dashboard works like live decisions can be made on it"). The notes
// themselves are never served.
const CURRENT_HOLDINGS_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json";

// The risk-transfer mechanism's live state (Ani directive, 2026-12-06):
// { "as_of": "YYYY-MM-DD", "brake": { "on": bool, "reasons": [...] },
// "transfers": [ { "source": "IREN", "destination": "ORCL" | null,
// "step_pct": 0.15, "slice_shares": n, "dest_shares": n,
// "action": "transfer" | "trim_to_cash" } ] }, written by the
// risk-transfer job in the same goal workspace. The dashboard reads it
// verbatim on the same per-serve path as the holdings/zones reads and
// only surfaces each held name's armed transfer as a suffix on its
// decision chip — it never computes a transfer. A missing or
// unreadable file means no suffix anywhere, exactly as if no transfer
// were armed.
const RISK_TRANSFER_STATE_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/risk-transfer-state.json";
// Delta risk analyst live state (adopted 2026-12-13), written by its hook.
const DELTA_ANALYST_STATE_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/delta-analyst-state.json";

// The IREN VWAP-extension alert hook's own state (Ani, 2026-12-06: the
// board's status pill must match the alerts). The hook
// (~/hooks/scripts/iren-vwap-fade-alerts.sh) records each session's
// fired alert times in its hook state as { "date": "YYYY-MM-DD",
// "sent": ["HH:MM", ...] } (ET fire times of the extension alerts it
// actually sent). The dashboard reads that record verbatim for the
// status pill's VWAP state — it never computes a VWAP extension
// itself. A missing or unreadable file simply removes the VWAP state
// from the pill; nothing is invented in its place.
const VWAP_HOOK_STATE_PATH = "/home/hatch/hooks/state/iren-vwap-fade-alerts.json";

// Company-verified earnings dates (Ani, 2026-12-06): the ONLY dates
// the earnings-eve decision may use — each recorded from the
// company's own announcement, never from the Yahoo feed alone (the
// 2026-11-30 CRDO failure). Shape: { "<TICKER>": [{ "date":
// "YYYY-MM-DD", "timing": "AMC"|"BMO"|null, ... }] }. The dashboard
// reads it verbatim for the action queue's earnings-eve row; a
// missing or unreadable file simply removes that row type.
const EARNINGS_VERIFIED_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/earnings_verified.json";

// The risk-transfer destination hook's own state (Ani, 2026-12-06):
// { "tracked": { "<SOURCE>|<DEST>|<state as_of>": { "prev": ...,
// "fired": bool } } } — written by the hook runtime when the hook
// polls; a destination that entered its support zone under the
// current arming carries fired=true. The dashboard reads it verbatim
// for the action queue's ENTER row. The file does not exist until
// the hook first evaluates in market hours — absent is normal and
// simply removes that row type; nothing is invented in its place.
const DESTINATION_HOOK_STATE_PATH = "/home/hatch/hooks/state/risk-transfer-destination-alerts.json";

// The stock system's macro catalyst calendar (Federal Reserve FOMC
// calendar + BLS release schedules, verified 2026-11-08/09 and
// extended through Oct 2027): plain date lists per series (fomc /
// cpi / jobs / ppi / elections). The dashboard's Catalysts timeline
// is built ONLY from this file's dates plus company-verified
// earnings — a date in neither file is never shown.
const CATALYST_CALENDAR_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/catalyst_calendar.json";

// The logged scenario calls (files/scenario-calls-log.md): every
// "most probable scenario" Buddy stated, with its driver, override
// and checkpoints. The ticker detail's scenario simulation takes its
// call tokens (override prices, checkpoint level) from this file —
// a name with no logged call gets the beta paths only, no tokens.
const SCENARIO_LOG_PATH =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/scenario-calls-log.md";

// The DeepSeek tone layer's per-ticker release files
// (files/tone_layer_deepseek/<TICKER>.json): every scored EDGAR
// earnings release for the name — reaction date, the reader's
// one-sentence summary of what the release said, and the reported
// quarter's revenue / net income / gross margin the reader
// extracted. This is the sentiment analyst's own source (the same
// files completed_grades.py reads). The dashboard reads the file
// for ONE ticker per call — the ticker detail's analyst strip
// quotes the latest release's summary and reported figures as the
// plain-language reasons behind the sentiment / fundamental reads.
// A name with no scored release has no file — absent is honest and
// the strip falls back to its no-release wording.
const TONE_RELEASE_DIR =
  "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/tone_layer_deepseek";

const DESK_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/deepmatter-tracking";
const DESK_LATEST_PATH = `${DESK_DIR}/latest.json`;
const DESK_HISTORY_PATH = `${DESK_DIR}/snapshots.jsonl`;
const DESK_BASELINE_PATH = `${DESK_DIR}/snapshots-baseline-2026-11-11.json`;

export const privileged = definePrivilegedContracts({
  readGradesSnapshot: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readGradeMarkers: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readGradeActionsHistory: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readChallengerTrack: {
    request: z.object({}),
    response: z.object({
      statusFound: z.boolean(),
      statusContent: z.string().nullable(),
      ledgerFound: z.boolean(),
      ledgerContent: z.string().nullable(),
    }),
  },
  readHybrid33Track: {
    request: z.object({}),
    response: z.object({
      statusFound: z.boolean(),
      statusContent: z.string().nullable(),
      ledgerFound: z.boolean(),
      ledgerContent: z.string().nullable(),
    }),
  },
  readH3Ledger: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readC5v3Track: {
    request: z.object({}),
    response: z.object({
      statusFound: z.boolean(),
      statusContent: z.string().nullable(),
      ledgerFound: z.boolean(),
      ledgerContent: z.string().nullable(),
    }),
  },
  readDeskTracking: {
    request: z.object({}),
    response: z.object({
      latestFound: z.boolean(),
      latestContent: z.string().nullable(),
      historyFound: z.boolean(),
      historyContent: z.string().nullable(),
      baselineFound: z.boolean(),
      baselineContent: z.string().nullable(),
    }),
  },
  readEarningsDates: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readZonesTrendlines: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readOvernightPrices: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readCurrentHoldings: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readRiskTransferState: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readDeltaAnalystState: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readVwapHookState: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readEarningsVerified: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readDestinationHookState: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readCatalystCalendar: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readScenarioLog: {
    request: z.object({}),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
  readToneRelease: {
    request: z.object({ ticker: z.string().min(1).max(10) }),
    response: z.object({ found: z.boolean(), content: z.string().nullable() }),
  },
});

export const privilegedHandlers = definePrivilegedHandlers(privileged, {
  async readGradesSnapshot() {
    try {
      const content = await readFile(GRADES_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readGradeMarkers() {
    try {
      const content = await readFile(GRADE_MARKERS_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readGradeActionsHistory() {
    try {
      const content = await readFile(GRADE_ACTIONS_HISTORY_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readChallengerTrack() {
    let statusContent: string | null = null;
    let ledgerContent: string | null = null;
    try {
      statusContent = await readFile(CHALLENGER_STATUS_PATH, "utf8");
    } catch {
      /* missing status keeps the previously stored track state */
    }
    try {
      ledgerContent = await readFile(CHALLENGER_LEDGER_PATH, "utf8");
    } catch {
      /* missing ledger keeps the previously stored track state */
    }
    return {
      statusFound: statusContent != null,
      statusContent,
      ledgerFound: ledgerContent != null,
      ledgerContent,
    };
  },
  async readHybrid33Track() {
    let statusContent: string | null = null;
    let ledgerContent: string | null = null;
    try {
      statusContent = await readFile(HYBRID33_STATUS_PATH, "utf8");
    } catch {
      /* missing status keeps the previously stored track state */
    }
    try {
      ledgerContent = await readFile(HYBRID33_LEDGER_PATH, "utf8");
    } catch {
      /* missing ledger keeps the previously stored track state */
    }
    return {
      statusFound: statusContent != null,
      statusContent,
      ledgerFound: ledgerContent != null,
      ledgerContent,
    };
  },
  async readH3Ledger() {
    try {
      const content = await readFile(H3_LEDGER_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readC5v3Track() {
    let statusContent: string | null = null;
    let ledgerContent: string | null = null;
    try {
      statusContent = await readFile(C5V3_STATUS_PATH, "utf8");
    } catch {
      /* missing status keeps the previously stored track state */
    }
    try {
      ledgerContent = await readFile(C5V3_LEDGER_PATH, "utf8");
    } catch {
      /* missing ledger keeps the previously stored track state */
    }
    return {
      statusFound: statusContent != null,
      statusContent,
      ledgerFound: ledgerContent != null,
      ledgerContent,
    };
  },
  async readDeskTracking() {
    let latestContent: string | null = null;
    let historyContent: string | null = null;
    let baselineContent: string | null = null;
    try {
      latestContent = await readFile(DESK_LATEST_PATH, "utf8");
    } catch {
      /* missing latest keeps the previously stored Desk doc */
    }
    try {
      historyContent = await readFile(DESK_HISTORY_PATH, "utf8");
    } catch {
      /* the tracker appends the history file from its first change on;
         absent is normal, not an error */
    }
    try {
      baselineContent = await readFile(DESK_BASELINE_PATH, "utf8");
    } catch {
      /* baseline missing only if the tracker folder was moved */
    }
    return {
      latestFound: latestContent != null,
      latestContent,
      historyFound: historyContent != null,
      historyContent,
      baselineFound: baselineContent != null,
      baselineContent,
    };
  },
  async readEarningsDates() {
    try {
      const content = await readFile(EARNINGS_DATES_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readZonesTrendlines() {
    try {
      const content = await readFile(ZONES_TRENDLINES_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readOvernightPrices() {
    try {
      const content = await readFile(OVERNIGHT_PRICES_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file is the normal state outside the writer's runs —
      // the resolver then stores no overnight line at all.
      return { found: false, content: null };
    }
  },
  async readCurrentHoldings() {
    try {
      const content = await readFile(CURRENT_HOLDINGS_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → no held set → no decision strip anywhere,
      // never an invented position.
      return { found: false, content: null };
    }
  },
  async readRiskTransferState() {
    try {
      const content = await readFile(RISK_TRANSFER_STATE_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → no armed transfers → chips render exactly as
      // they did before the mechanism existed, never an error state.
      return { found: false, content: null };
    }
  },
  async readDeltaAnalystState() {
    try {
      const content = await readFile(DELTA_ANALYST_STATE_PATH, "utf8");
      return { found: true, content };
    } catch {
      return { found: false, content: null };
    }
  },
  async readVwapHookState() {
    try {
      const content = await readFile(VWAP_HOOK_STATE_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → the status pill simply has no VWAP state —
      // the extension is never computed or guessed here.
      return { found: false, content: null };
    }
  },
  async readEarningsVerified() {
    try {
      const content = await readFile(EARNINGS_VERIFIED_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → no earnings-eve queue rows, never guessed ones.
      return { found: false, content: null };
    }
  },
  async readDestinationHookState() {
    try {
      const content = await readFile(DESTINATION_HOOK_STATE_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → no destination-at-support queue rows; the
      // hook has simply not recorded a fire state yet.
      return { found: false, content: null };
    }
  },
  async readCatalystCalendar() {
    try {
      const content = await readFile(CATALYST_CALENDAR_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → the Catalysts timeline carries verified
      // earnings only; no macro date is ever invented.
      return { found: false, content: null };
    }
  },
  async readScenarioLog() {
    try {
      const content = await readFile(SCENARIO_LOG_PATH, "utf8");
      return { found: true, content };
    } catch {
      // Missing file → scenario simulations carry beta paths only,
      // never invented call tokens.
      return { found: false, content: null };
    }
  },
  async readToneRelease(args: { ticker: string }) {
    // The ticker becomes a file name — accept only plain ticker
    // characters so no path can escape the tone directory.
    const t = args.ticker.toUpperCase();
    if (!/^[A-Z0-9.]{1,10}$/.test(t) || t.includes("..")) return { found: false, content: null };
    try {
      const content = await readFile(`${TONE_RELEASE_DIR}/${t}.json`, "utf8");
      return { found: true, content };
    } catch {
      // No scored release for this name → the strip shows its
      // no-release wording; nothing is invented in its place.
      return { found: false, content: null };
    }
  },
});
