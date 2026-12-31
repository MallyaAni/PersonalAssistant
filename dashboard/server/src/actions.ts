// Stock Dashboard actions.
//
// Data path (per DATA-PLAN.md):
// - refreshDashboard fetches live quotes + daily OHLCV history for the whole
//   watchlist via ctx.tool.finance_ticker, computes technicals server-side
//   (9/21/50 EMAs, Bollinger Bands, ATR, RSI, candle structure, setup score),
//   refreshes sourced catalysts / earnings via web search, and upserts one
//   snapshot row per ticker. For tickers with H3 grade markers it also
//   stores deep weekly + monthly bars so every grade marker has a chart
//   bar to sit on.
// - getDashboard serves the cached snapshots instantly (Friday-close data
//   on a weekend open), plus market mood, the catalyst guard state, the
//   QQQ-gated IREN scenarios and the H3 grades snapshot — all computed
//   from the cached rows so level edits re-derive instantly without a
//   refetch.
// - refreshPrices is the live-poll path: while the dashboard is open
//   during market or extended hours (pre-market / after-hours /
//   overnight) the client calls it about every 90 seconds and
//   it updates the quote fields (price, day change, day high/low,
//   as-of) in the stored snapshots, maintains the separate
//   extended-hours price line (snapshot ext* fields — display only,
//   never a decision input; see the extended-hours block above
//   fetchYahooExtended), AND recomputes the price-driven
//   valuation multiples from the live price over the stored
//   fundamentals (applyLiveValuation / liveValuationPatch), so the
//   sector medians and CHEAP/RICH verdicts move with prices. Grades,
//   the paper trade, the guard, risk and holdings are never touched
//   by it; the fundamentals themselves change only at the full
//   refresh.
// - Quote source: ctx.tool.finance_ticker is primary; when its resolver
//   misses a symbol (the 2026-11-09 outage: QQQ, MU, SPY, NVDA, MSFT,
//   ORCL, NBIS, VIXY, JPM, COST, LIN) the Yahoo Finance chart API
//   (fetchYahoo below) supplies the quote and history instead. Both
//   refresh paths use the same primary → fallback chain, and a ticker
//   is reported failed only when both sources miss.
// - getTickerDetail returns one ticker's chart payload: candles with
//   per-bar EMAs on daily / weekly / monthly bars, its own levels (the
//   user's saved levels for IREN/QQQ; calculated pivot / support /
//   resistance from its own price data for every other ticker), the H3
//   grade markers resolved by date onto each series, the support /
//   resistance zones + trendlines computed from its daily bars with the
//   live system's zones_trendlines method, and a NEXT if-then actionable
//   box. Ideas are proposed leans only — never buy/sell calls; the final
//   decision is always Ani's.
// - The board carries ONLY the live strategy (H3 grades + paper trade +
//   holdings). The superseded 9/21 reclaim system — signal arrows,
//   per-ticker backtests, the Strategy panel, Best Buy / Best Sell ideas,
//   the rotation read — was removed entirely on 2026-11-08 at Ani's
//   direction, server payloads included.

import { defineAction, z, type ActionsModule, type Ctx } from "@hatch/space-sdk";
import { asc, eq } from "drizzle-orm";
import { privileged } from "@space/privileged";
import * as schema from "./schema";
import {
  type ActionQueueRow,
  type C5v3Track,
  type CatalystEntry,
  type DailyGrades,
  type DecisionStrip,
  type DeskDoc,
  ET_DATE_FMT,
  type Hybrid33Track,
  type RiskTransferDoc,
  type Rotation,
  type ScenarioCallInfo,
  type StatusPill,
  type StrategyTrack,
  type VerifiedEarning,
  type ZonesFileEntry,
  actionQueueRowSchema,
  buildActionQueue,
  emaSeries,
  buildCatalystTimeline,
  buildDecisionStrip,
  buildDeskDoc,
  buildRotation,
  buildStatusPill,
  buildToday,
  dedupePeriodBars,
  deriveDeskTransitions,
  deriveHistoryGradeChanges,
  deriveGradeTimeline,
  DESK_BASELINE_DATE,
  enrichSleeveMarkers,
  mergeDeskHistory,
  reconcileDeskDoc,
  isCompletedGradeRun,
  mergeGradeMarkers,
  gradeActionsHistoryDocSchema,
  gradeMarkersDocSchema,
  parseGradeActionsHistoryFile,
  parseGradeMarkersFile,
  resolveMarkerBars,
  type ChartMarker,
  type GradeActionsHistoryDoc,
  gradeMarkerSchema,
  type GradeMarkersDoc,
  buildZonesTrendlinesPayload,
  c5v3TrackSchema,
  catalystEntrySchema,
  decisionStripSchema,
  deskChangeSchema,
  deskDocSchema,
  extSessionOf,
  fmtDateFull,
  hybrid33TrackSchema,
  parseC5v3Track,
  parseCatalystCalendar,
  parseDailyGrades,
  parseDestinationFires,
  parseHeldTickers,
  parseHoldingsPositions,
  parseHybrid33Track,
  parsePositionDetails,
  parseRiskTransferDoc,
  liveRiskTransfers,
  parseAnalystStates,
  parseScenarioLog,
  parseStrategyTrack,
  regimeOnOf,
  parseVerifiedEarnings,
  parseVerifiedEarningsFull,
  parseVwapHookState,
  parseZonesFile,
  rotationSchema,
  statusPillSchema,
  strategyTrackSchema,
  todayET,
  todaySchema,
  zonesTrendlinesSchema,
  type Bar,
  type Level,
  type Snapshot,
  type ValuationData,
  type YahooExt,
  type CnbcExt,
  type OvernightFileQuote,
  type IntradayBar,
  type QuoteData,
  type ScenarioSim,
  IREN_SUPPORT_ZONE,
  QQQ_SUPPORT_ZONE,
  QQQ_BEAR_ZONE,
  missingMajorEventSeeds,
  IREN_SETTINGS_NOTE,
  IREN_SETTINGS_NOTE_UNTIL,
  actionableLevelsFor,
  actionableSchema,
  aggregateWeekly,
  applyLiveValuation,
  buildActionable,
  buildAnalyst,
  buildBuyCandidates,
  buildChartLevels,
  buildEarningsBlock,
  buildGuard,
  buildLiveDowngrade,
  buildLiveGuard,
  buildMajorEvents,
  buildNextCatalyst,
  buildPeerGroups,
  buildPositionHeaders,
  dailySwing,
  buildPositionsList,
  buildScenarioSim,
  buildTechnicals,
  buyCandidateSchema,
  computeZonesTrendlines,
  dailySeriesBases,
  fetchCnbcExtended,
  fetchEvHistSeries,
  fetchYahoo,
  fetchYahooExtended,
  fetchYahooIntradayCached,
  sessionVwap,
  fetchYahooValuations,
  lazyHistExtendTried,
  lazyHistMissed,
  levelSchema,
  levelsForTicker,
  liveValuationPatch,
  mergeEarnings,
  mondayOf,
  parseOvernightPrices,
  PEER_GROUPS,
  peerGroupFor,
  peerGroupSchema,
  pickToneRecord,
  primaryLooksWrong,
  reconciledMarketCap,
  repairPeriodTail,
  resolveExtQuote,
  resolveRegularPrice,
  scenarioSimSchema,
  settingsSchema,
  shortCompanyName,
  snapshotSchema,
} from "../../shared/compose";
import { ALL_TICKERS, TIER_OF } from "../../shared/compose/universe";
import {
  BRANCH_RE,
  backtestResultSchema,
  changeKindSchema,
  changeProposalSchema,
  evaluateChangeGate,
  type ChangeProposal,
} from "../../shared/compose/change-gate";
import {
  analystReasonsSchema,
  gradesSnapshotSchema,
  parseGradesFile,
  type GradesSnapshot,
  type ToneRecord,
} from "../../shared/compose/grades";

// ---------------------------------------------------------------------------
// Watchlist universe (user's tiers; AVAV excluded per her instruction; no
// crypto). VIX index is not fetchable (see DATA-PLAN) — VIXY is the labelled
// volatility proxy; her VIX level lives in settings as a reference.
// ---------------------------------------------------------------------------



// work at any time").

// The last COMPLETED daily bar in a stored series: during the
// regular session a bar dated today is still in progress — its
// "close" is just the live price (the Yahoo series' own comment in
// fetchYahoo says exactly this) — so the last completed bar is the
// one before it. In every other session the series' last bar is a
// finished session's bar (today's, once the regular session has
// completed; an earlier session's otherwise). Anything that must
// run off a CLOSE — above all the decision strip's confirmed-close
// test — resolves its close through here or through the zones
// file's verified last_close, never through a raw last bar: on
// 2026-12-08 an in-progress bar's live print ($13.01, below the
// [13.07–14.05] inside zone) was read as IREN's "last close" and
// printed TRIM ON CONFIRMED CLOSE / "TRIM IREN 15%" intraday, when
// the completed-close read was WAIT all day (the actual close,
// $13.35, finished back inside the zone).
// sector higher is visible at a glance). The chart API above needs no





// ---------------------------------------------------------------------------
// H3 grades snapshot — READ ONLY, BENCHMARK since 2026-11-09. The paper
// trade's own grading job writes grades.json (H2 equal-weight
// no-sentiment grading: fundamental / technical / value / rotation
// analysts, value weight 1, veto on) at ~07:39 and ~19:39 ET on
// weekdays; refreshDashboard reads it via the privileged file handler
// and stores the parsed payload here. This code NEVER computes a grade.
// Since a challenger hybrid became the live system of record (test
// #35 on 2026-11-09; test #33 plain, unscaled, since 2026-11-11), the
// reset block serves only the grade letters, conviction and the
// per-name predicted risk — the file's reset actions, sizes and
// paper-tracker state are not mapped (see gradeNameSchema below).
// Since Ani's 2026-11-11 Desk-only directive the snapshot is a
// SERVER-SIDE RECORD ONLY: no local grade is displayed anywhere on
// the board (the grades section shows the DeepMatter Desk grades).
// The payload is still served and still feeds the earnings guard
// (nameBlocks) and the sleeve markers' session enrichment.
// ---------------------------------------------------------------------------


// Read the fresh grades.json through the privileged handler and replace
// the stored snapshot. Any failure (file missing, malformed) keeps the
// previously stored snapshot untouched.

// Overnight writer file via privileged layer (shared parser in compose/ext).
async function loadOvernightFileQuotes(ctx: Ctx, now: Date): Promise<Map<string, OvernightFileQuote>> {
  try {
    const res = await ctx.executePrivileged(privileged.readOvernightPrices, {});
    if (!res.found || !res.content) return new Map();
    return parseOvernightPrices(res.content, now);
  } catch {
    return new Map();
  }
}

async function syncGradesSnapshot(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradesSnapshot, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradesFile(res.content);
    if (!parsed) return false;
    // Completed grades only (2026-12-15 META fix): an intraday
    // provisional regeneration (latest_close = today, generated
    // before the 16:00 ET close) never replaces the stored
    // completed snapshot — the analyst strip and every grade
    // surface keep reading the last completed run until the EOD
    // run lands.
    if (!isCompletedGradeRun(parsed.generatedAt, parsed.latestClose)) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeSnapshots);
    await db.insert(schema.gradeSnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGrades(ctx: Ctx): Promise<GradesSnapshot | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradesSnapshotSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Upcoming earnings dates — mirrored from the stock system's own
// earnings file (files/data/earnings_dates.json: per-ticker report
// dates via yfinance, maintained by fetch_earnings_dates.py). The
// earnings table previously held only its one-time CRWV seed, so
// once that date passed the board's Catalysts strip showed no
// earnings at all — even though the system's file carries a next
// date for nearly every watchlist name (gap audit 2026-11-13). The
// sync stores each watchlist name's NEXT date on or after today
// (ET). ETFs have no earnings and stay absent; a name whose next
// date the file does not yet carry (it just reported — AMAT, NBIS,
// CRWV in Nov 2026) stays absent too, never invented. A missing or
// malformed file keeps the stored rows untouched. Throttled to the
// source-sync cadence when called from the dashboard load path;
// the refresh actions force it.
// ---------------------------------------------------------------------------
let earningsSyncAtMs = 0;
async function syncEarningsDates(ctx: Ctx, force = false): Promise<boolean> {
  const nowMs = Date.now();
  if (!force && nowMs - earningsSyncAtMs < SOURCE_SYNC_MAX_AGE_MS) return false;
  try {
    const res = await ctx.executePrivileged(privileged.readEarningsDates, {});
    if (!res.found || !res.content) return false;
    const raw = JSON.parse(res.content) as Record<string, { dates?: unknown }>;
    const today = todayET();
    const rows: { ticker: string; eventDate: string; label: string }[] = [];
    for (const ticker of ALL_TICKERS) {
      const dates = raw[ticker]?.dates;
      if (!Array.isArray(dates)) continue;
      const upcoming = dates
        .filter((d): d is string => typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) && d >= today)
        .sort();
      const next = upcoming[0];
      if (!next) continue;
      rows.push({ ticker, eventDate: next, label: fmtDateFull(next) });
    }
    const db = ctx.db<typeof schema>();
    await db.delete(schema.earnings);
    if (rows.length > 0) await db.insert(schema.earnings).values(rows);
    earningsSyncAtMs = nowMs;
    return true;
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------------------
// The challenger paper track — the LIVE SYSTEM OF RECORD's forward
// track (of record since 2026-11-09; it ran test #35 vol-scaled, then
// test #33 plain hybrid from the Nov 12, 2026 session, and since Ani
// adopted test #72 subsector rotation on 2026-11-12 it runs #72 from
// the Nov 13, 2026 session — one continuous track across the switches;
// #33 itself continues in parallel on its own track, hybrid33 below).
// READ ONLY: the challenger paper track's own
// job writes status.json + ledger.csv in challenger-paper-trading/
// (weekdays ~16:05 ET) and the H3 benchmark's ledger.csv in
// h3-paper-trading/; refreshDashboard reads all three via the privileged
// handlers and stores the parsed payload here. This code NEVER computes
// the strategy — regime, weight w, values and returns are the track's
// own recorded numbers, served verbatim (fractions converted to %).
// ---------------------------------------------------------------------------
// Read the fresh track files through the privileged handlers and replace
// the stored state. Any failure (files missing, malformed) keeps the
// previously stored state untouched.
async function syncStrategyTrack(ctx: Ctx): Promise<boolean> {
  try {
    const [track, h3] = await Promise.all([
      ctx.executePrivileged(privileged.readChallengerTrack, {}),
      ctx.executePrivileged(privileged.readH3Ledger, {}),
    ]);
    if (!track.statusFound || !track.statusContent || !track.ledgerFound || !track.ledgerContent) return false;
    const parsed = parseStrategyTrack(track.statusContent, track.ledgerContent, h3.found ? h3.content : null);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.strategyTrackSnapshots);
    await db.insert(schema.strategyTrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadStrategyTrack(ctx: Ctx): Promise<StrategyTrack | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return strategyTrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// C5-V3 forward paper track — test #47 (adopted 2026-11-10): the
// COMPLETED grading system (DeepSeek tone) run forward as a paper
// track. READ ONLY: its job writes status.json + ledger.csv in
// c5v3-paper-trading/; refreshDashboard reads both via the privileged
// handler and stores the parsed payload here, exactly like the #33
// challenger track. This code NEVER computes the track — cash, value,
// started state and the open sleeve position are the track's own
// recorded numbers; the series is one point per ledger row (the
// INITIALISE row dated 2026-11-23 at $10,000 first), with the
// cumulative return derived from the recorded total_value against the
// $10,000 start, the same rebasing the tracker chart applies to H3.
// ---------------------------------------------------------------------------
async function syncC5v3Track(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readC5v3Track, {});
    if (!res.statusFound || !res.statusContent || !res.ledgerFound || !res.ledgerContent) return false;
    const parsed = parseC5v3Track(res.statusContent, res.ledgerContent);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.c5v3TrackSnapshots);
    await db.insert(schema.c5v3TrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadC5v3Track(ctx: Ctx): Promise<C5v3Track | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return c5v3TrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// #33 plain hybrid — the PARALLEL live paper track (hybrid33-paper-
// trading). #33 did not stop when test #72 became the system of record:
// per Ani's direction (2026-11-12) it keeps running alongside from the
// Nov 13, 2026 session, branching from the same $10,224.58 the
// challenger track held at the switch, zero-cost from the branch.
// READ ONLY: its job writes status.json + ledger.csv in
// hybrid33-paper-trading/ — the same file shapes as the challenger
// track — and this code reads them via the privileged handler exactly
// like the challenger track, serving only the alongside line's fields
// (running value, cumulative return, drawdown, session count, regime).
// The dashboard NEVER computes the track.
// ---------------------------------------------------------------------------
async function syncHybrid33Track(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readHybrid33Track, {});
    if (!res.statusFound || !res.statusContent || !res.ledgerFound || !res.ledgerContent) return false;
    const parsed = parseHybrid33Track(res.statusContent, res.ledgerContent);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.hybrid33TrackSnapshots);
    await db.insert(schema.hybrid33TrackSnapshots).values({
      payload: JSON.stringify(parsed),
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadHybrid33Track(ctx: Ctx): Promise<Hybrid33Track | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return hybrid33TrackSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Desk grades — READ ONLY. The tracker's snapshot files
// (latest.json + snapshots.jsonl history + the 2026-11-11 baseline,
// read verbatim via the privileged handler) carry the Desk's CURRENT
// grade for its 32 tracked names each weekday evening. Since
// 2026-11-24 the tracker is written from the local daily computation
// (grades.json daily_grades, the 16:10 close run) — the DeepMatter
// website is out of the loop entirely — and buildDeskDoc completes
// the doc from that same daily snapshot for the graded names the
// tracker's universe does not carry (see parseDailyGrades), so the
// board's grades are the daily run's grades for all 54 names from
// ONE source. And when the daily run's close date is NEWER than the
// tracker snapshot's — the run lands at 16:10, the tracker
// re-captures it in the evening — the run itself is the current
// snapshot for every name it carries (see buildDeskDoc's fresher-run
// rule, 2026-12-08). Forward snapshots only, never recalculated
// history.
// The stored doc serves: the current Desk grades + the Desk plan date
// (desk_as_of), each name's MOST RECENT Desk grade change anywhere in
// the snapshot history (diffing consecutive snapshots; the baseline
// counts as the first snapshot), the changes in the latest snapshot vs
// the previous one (for the Today panel), and EVERY recorded change
// per ticker (transitions — the chart's Desk grade markers are
// derived from these in getTickerDetail), plus each name's grade
// tenure start (gradeSince — the first snapshot date of the current
// grade's unbroken run, so the board can show how long a grade has
// held; a run reaching the first snapshot starts there, never
// earlier). A change is recorded only
// when the history actually contains it — nothing is fabricated, and
// there is NO Desk history before the 2026-11-11 baseline snapshot.
// If latest.json is missing or unreadable the sync keeps the
// previously stored doc; if none was ever stored, the board simply
// has no Desk data and renders exactly as before.
// ---------------------------------------------------------------------------
// Read the tracker files through the privileged handler and replace
// the stored Desk doc. Any failure (latest.json missing, malformed)
// keeps the previously stored doc untouched.
async function syncDeskSnapshot(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readDeskTracking, {});
    if (!res.latestFound || !res.latestContent) return false;
    // The daily computation the tracker itself is written from —
    // read alongside so buildDeskDoc can complete the doc for the
    // names outside the tracker's universe. A missing/unreadable
    // grades file just skips the completion, exactly like a missing
    // history file above.
    let daily: DailyGrades | null = null;
    try {
      const g = await ctx.executePrivileged(privileged.readGradesSnapshot, {});
      if (g.found && g.content) daily = parseDailyGrades(g.content);
    } catch {
      /* completion is best-effort; the tracker doc stands on its own */
    }
    const built = buildDeskDoc(res.latestContent, res.historyContent, res.baselineContent, daily);
    if (!built) return false;
    // Accumulate recorded grade history across syncs so a merged
    // name's transition/tenure survives past the one run that
    // revealed it (mergeDeskHistory, 2026-12-15).
    const parsed = mergeDeskHistory(await loadDesk(ctx), built);
    const db = ctx.db<typeof schema>();
    await db.delete(schema.deskSnapshots);
    await db.insert(schema.deskSnapshots).values({ payload: JSON.stringify(parsed), fetchedAt: new Date() });
    return true;
  } catch {
    return false;
  }
}

async function loadDesk(ctx: Ctx): Promise<DeskDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    // Reconcile on every load so a stored doc carrying a superseded
    // same-day provisional transition (META A+ → B, 2026-12-15)
    // never serves it, even before the next sync rewrites the row.
    return reconcileDeskDoc(deskDocSchema.parse(JSON.parse(last.payload)));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Grade markers — READ ONLY. grade_markers_daily.json (written by the
// same grading job as grades.json, after the reset files) carries
// per-ticker Buy / Hold / Sell markers from the DAILY completed-grades
// (C5-V3, DeepSeek tone) sleeve simulated over every session from the
// 2022-10-03 anchor: Buy = position opened at a session (graded A/A+),
// Hold = still held while still graded A/A+ at a session where the
// held name's grade letter changes, Sell = FULL exit (grade below A,
// shares to 0). Trim = PARTIAL exit only — it never fires under the
// daily sleeve's flat sizing; the type stays supported so a future
// sizing change renders automatically. The reset-era grade_markers.json
// remains on disk as the record but is no longer served.
// The `price` in the file is the sleeve simulation's Adj Close — a
// REFERENCE value for tap detail only. Markers are positioned BY DATE at
// the chart bar's own close, never at the file price (the chart's price
// scale is unadjusted closes). A sleeve marker carries a grade letter
// only as the history-derived label: the new grade at a session where
// the grade changed (see the grade-action history section below).
// This code NEVER computes a marker.
// ---------------------------------------------------------------------------
// Read the fresh grade_markers_daily.json through the privileged handler
// replace the stored doc. Any failure keeps the stored copy untouched.
async function syncGradeMarkers(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradeMarkers, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradeMarkersFile(res.content);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeMarkerSnapshots);
    await db.insert(schema.gradeMarkerSnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGradeMarkers(ctx: Ctx): Promise<GradeMarkersDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradeMarkersDocSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Per-name grade-action history — READ ONLY. grade_actions_uniform.json (uniform current-formula backfill; frozen grade_actions_daily.json kept as record, not displayed)
// (same grading job) carries, for EVERY ticker, one row per SESSION
// from the 2022-10-03 anchor: the grade, conviction, transition
// `action`, `action_occupancy` and Adj Close, point-in-time — a
// session's grade uses only data available at that session. Same row
// semantics as the reset actions file, at daily cadence. Occupancy:
// Buy = graded A/A+ and NOT held by the daily sleeve entering the
// session; Hold = A/A+ and held; Sell = held and below A; Wait =
// otherwise. The dashboard never computes grades — it stores this
// history verbatim and uses it to enrich the sleeve markers with
// their session grade / conviction / grade-change label, and (since
// 2026-12-15, Ani: "historical grades dont show") to derive the
// chart's historical grade-change chips for the span the Desk
// tracker cannot speak for — before its 2026-11-11 baseline for
// tracked names, every date for merged names it never carried (see
// deriveHistoryGradeChanges). On/after the baseline a tracked
// name's grade markers remain the Desk transitions alone, so the
// history file's frozen basis never contradicts the live grade.
// The occupancy / transition actions are never markers.
//
// The parser still normalises any bare `NaN` token (a name with no
// price at a session — pre-IPO periods, all Wait rows, never markers)
// to null before JSON.parse, as the reset file required.
// ---------------------------------------------------------------------------
async function syncGradeActionsHistory(ctx: Ctx): Promise<boolean> {
  try {
    const res = await ctx.executePrivileged(privileged.readGradeActionsHistory, {});
    if (!res.found || !res.content) return false;
    const parsed = parseGradeActionsHistoryFile(res.content);
    if (!parsed) return false;
    const db = ctx.db<typeof schema>();
    await db.delete(schema.gradeActionHistorySnapshots);
    await db.insert(schema.gradeActionHistorySnapshots).values({
      payload: JSON.stringify(parsed),
      generatedAt: parsed.generatedAt,
      fetchedAt: new Date(),
    });
    return true;
  } catch {
    return false;
  }
}

async function loadGradeActionsHistory(ctx: Ctx): Promise<GradeActionsHistoryDoc | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id));
  const last = rows[rows.length - 1];
  if (!last) return null;
  try {
    return gradeActionsHistoryDocSchema.parse(JSON.parse(last.payload));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Source freshness — Ani's standing rule (2026-11-12): "it has to work
// real time — nothing should be stale at any time." The file-backed
// panels (Desk grades, the completed-grades snapshot, the #33 strategy
// track, the C5-V3 track, the sleeve markers + grade history) were
// previously re-read ONLY by refreshDashboard (8am/8pm schedule +
// manual Refresh), so an evening source update — the Desk tracker
// capture, the desk nightly record (~19:51 ET), the C5-V3 track update
// (20:05 ET) — could sit unread until the next morning while the board
// kept serving the old capture. Now every stored source doc carries
// its fetchedAt, and any read path that finds its copy older than
// SOURCE_SYNC_MAX_AGE_MS re-reads the source files before serving.
// The syncs are plain local file reads through the privileged
// handlers — cheap, no quote fetches, no web search — so this runs on
// ordinary dashboard loads and on the client's refreshSources poll.
// ---------------------------------------------------------------------------
const SOURCE_SYNC_MAX_AGE_MS = 3 * 60 * 1000;

async function syncFileSourcesIfStale(ctx: Ctx, includeMarkers: boolean): Promise<string | null> {
  const db = ctx.db<typeof schema>();
  const now = Date.now();
  let checkedAt: number | null = null;
  const check = async (
    rows: { fetchedAt: Date }[],
    sync: () => Promise<boolean>,
    reload: () => Promise<{ fetchedAt: Date }[]>,
    force = false,
  ): Promise<void> => {
    let current = rows;
    const last = current[current.length - 1];
    if (force || !last || now - last.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS) {
      await sync();
      current = await reload();
    }
    const after = current[current.length - 1];
    if (after) checkedAt = Math.max(checkedAt ?? 0, after.fetchedAt.getTime());
  };
  // Grades + Desk doc sync on EVERY serve (2026-12-15, Ani: the
  // dashboard listener must update automatically and not lag):
  // these are two small local file reads, and the EOD grades run
  // must be on the board at the first load/poll after it lands,
  // not up to 3 minutes later. The grades-dashboard-listener hook
  // wakes the worker on grades.json change to call refreshSources;
  // this makes every ordinary load equally current. The heavier
  // track/marker docs keep the 3-minute cadence below.
  await check(
    await db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id)),
    () => syncDeskSnapshot(ctx),
    async () => db.select().from(schema.deskSnapshots).orderBy(asc(schema.deskSnapshots.id)),
    true,
  );
  await check(
    await db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id)),
    () => syncGradesSnapshot(ctx),
    async () => db.select().from(schema.gradeSnapshots).orderBy(asc(schema.gradeSnapshots.id)),
    true,
  );
  await check(
    await db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id)),
    () => syncStrategyTrack(ctx),
    async () => db.select().from(schema.strategyTrackSnapshots).orderBy(asc(schema.strategyTrackSnapshots.id)),
  );
  await check(
    await db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id)),
    () => syncC5v3Track(ctx),
    async () => db.select().from(schema.c5v3TrackSnapshots).orderBy(asc(schema.c5v3TrackSnapshots.id)),
  );
  await check(
    await db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id)),
    () => syncHybrid33Track(ctx),
    async () => db.select().from(schema.hybrid33TrackSnapshots).orderBy(asc(schema.hybrid33TrackSnapshots.id)),
  );
  if (includeMarkers) {
    await check(
      await db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
      () => syncGradeMarkers(ctx),
      async () => db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
    );
    await check(
      await db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
      () => syncGradeActionsHistory(ctx),
      async () => db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
    );
  }
  // Earnings dates ride the same freshness lane (throttled inside
  // syncEarningsDates to this same cadence; the table has no
  // fetchedAt of its own to check against).
  await syncEarningsDates(ctx);
  return checkedAt != null ? new Date(checkedAt).toISOString() : null;
}

async function ensureSeeds(ctx: Ctx) {
  const SNDK_ENTRY_PRICE: number | null = null;
  const IREN_ENTRY_PRICE: number | null = null;
  const db = ctx.db<typeof schema>();
  const existing = await db.select().from(schema.tickerSettings);
  if (existing.length === 0) {
    await db.insert(schema.tickerSettings).values([
      {
        ticker: "IREN",
        shares: 8514,
        entryPrice: 22.46,
        // Corrected 2026-11-18 per the level audit (§5): the old seed
        // carried Break-even 24.28 (a retired, exited position's
        // basis), Pivot 23.34 and Resistance 24.50 (no basis in any
        // bar, pivot calc or zone) and a bare Support 2 at 15.23.
        // What remains carries its provenance in its label: 22.46 is
        // Ani's current cost basis — a position fact, never a level;
        // 17.16 is the 2026-11-05 low, 1 touch (weak); the support
        // zone is the full-history cluster [14.95–16.09], 6 touches,
        // with the trigger on its low edge. Pivots are NOT seeded —
        // they roll in fresh at serve time (see mergeRollingLevels).
        levels: JSON.stringify([
          { label: "Break-even — his cost basis", price: 22.46, kind: "breakeven" },
          { label: "Support — Nov 5, 2026 low · 1 touch (weak)", price: 17.16, kind: "support" },
          IREN_SUPPORT_ZONE,
        ] satisfies Level[]),
      },
      {
        ticker: "QQQ",
        shares: 400,
        entryPrice: null,
        // Corrected 2026-11-18 per the level audit (§§4–5): the old
        // seed froze one-day Nov 6 computations as constants (Pivot
        // 658.21, Resistance 662.41, 200-day 680.89) and carried a
        // bare Bear level 608 with no basis. Pivots and the 200-day
        // now roll in fresh at serve time (mergeRollingLevels + the
        // snapshot's SMA200); the saved rows are the two grounded
        // zones: 647.05 (Nov 5, 2026 low, 1 touch — the zone engine's
        // own support zone) and the 6-touch bear support zone
        // [591.33–610.15] that replaces the bare 608 single.
        levels: JSON.stringify([QQQ_SUPPORT_ZONE, QQQ_BEAR_ZONE] satisfies Level[]),
      },
      {
        ticker: "VIX",
        shares: null,
        entryPrice: null,
        levels: JSON.stringify([{ label: "VIX ref (Nov 6 close)", price: 25.64, kind: "reference" }] satisfies Level[]),
      },
    ]);
  }
  const earn = await db.select().from(schema.earnings);
  if (earn.length === 0) {
    await db.insert(schema.earnings).values([{ ticker: "CRWV", eventDate: "2026-11-10", label: "CoreWeave earnings — Tue Nov 10, after close" }]);
  }
  const majors = await db.select().from(schema.majorEvents);
  if (majors.length === 0) {
    await db.insert(schema.majorEvents).values([
      { eventDate: "2026-11-03", endDate: "2026-11-05", label: "Midterm elections — results Nov 4; Texas data-center policy risk", scope: "all" },
    ]);
  }
  // FOMC under Chair Warsh is a standing high-uncertainty catalyst with
  // NO assumed direction — Warsh gives no forward guidance, so the
  // morning's gaps/futures decide. It was a guard event until the
  // 2026-12-02 test #89 verdict (Warsh-regime event study, n=4): the
  // FOMC window showed no edge, so the FOMC leg was REMOVED from the
  // catalyst guard the same day — FOMC is context only now. The
  // meetings stay on the Catalysts calendar scoped "context", which
  // the guard never arms on (isGuardEvent). Next meeting Dec 8–9,
  // 2026, decision Wed Dec 9 (Federal Reserve calendar, cross-checked
  // Nov 7, 2026). Added independently of the first-run seed above so
  // existing installs get it too; never duplicated.
  const hasFomcDec = majors.some((m) => m.eventDate === "2026-12-09");
  if (!hasFomcDec) {
    await db.insert(schema.majorEvents).values([
      {
        eventDate: "2026-12-09",
        endDate: null,
        label: "FOMC rate decision — Dec 8–9 meeting, Chair Warsh, no forward guidance; high-uncertainty catalyst, no assumed direction",
        scope: "context",
      },
    ]);
  }
  // The 2027 FOMC decision days (gap audit 2026-11-13): the stock
  // system's catalyst calendar was extended through Oct 2027 on
  // 2026-11-13, but the dashboard's guard calendar still stopped at
  // Dec 2026, so no 2027 guard window could ever arm here. Dates are
  // the Federal Reserve FOMC meeting calendar's 2027 rate-setting
  // decision days (federalreserve.gov/monetarypolicy/
  // fomccalendars.htm, page last updated 2026-11-12), copied from
  // the system's catalyst_calendar.json which records the same
  // extension and its verification. The Nov 16–17, 2027 meeting is
  // a Monetary Policy Strategy Meeting, not rate-setting, and is
  // deliberately NOT a guard event. Inserted per date, like the
  // Dec 2026 meeting above, so existing installs pick the calendar
  // up on their next load; never duplicated. Since the 2026-12-02
  // test #89 verdict the rate-setting meetings are context too
  // (scope "context" — see the Dec 2026 block above), not guards.
  // Insert every missing seed, keyed date+label+scope (Dec 29,
  // 2026 gap fix): the old loop deduped by date alone, so a new
  // guard event sharing a date with an existing row (e.g. FOMC
  // context) was silently skipped, pre-2027 seeds never landed,
  // and endDate was dropped. Preserve seed scope/endDate exactly —
  // forcing "context" disarmed the Jan 1 2027 chip-law guard seed,
  // which is scope "all"; FOMC seeds carry "context" themselves.
  for (const f of missingMajorEventSeeds(majors)) {
    await db.insert(schema.majorEvents).values([{ eventDate: f.eventDate, endDate: f.endDate, label: f.label, scope: f.scope }]);
  }
  // Correction (2026-12-29): a chip-law row inserted as "context" by
  // the pre-fix seeding above is re-scoped to "all" so the guard can
  // arm; matched by label, only while still "context".
  const chipRows = await db.select().from(schema.majorEvents);
  for (const m of chipRows) {
    if (m.scope === "context" && m.label.startsWith("Chip law takes effect")) {
      await db.update(schema.majorEvents).set({ scope: "all" }).where(eq(schema.majorEvents.id, m.id));
    }
  }
  // Correction (2026-12-02, test #89): FOMC rows seeded as guard
  // events (scope "all") before the FOMC leg was removed are
  // re-scoped to "context" in the live table too — matched by their
  // label, only while still scoped "all", so the correction lands
  // exactly once and never touches a row whose scope was set any
  // other way.
  const fomcRows = await db.select().from(schema.majorEvents);
  for (const m of fomcRows) {
    if (m.scope === "all" && m.label.startsWith("FOMC rate decision")) {
      await db.update(schema.majorEvents).set({ scope: "context" }).where(eq(schema.majorEvents.id, m.id));
    }
  }
  // IREN position note for the Today panel: on 2026-11-11 Ani sold all
  // her IREN shares and sold 100 IREN $20 puts expiring Fri Nov 13,
  // 2026 (confirmed by her in chat; dashboard IREN settings were set to
  // 0 shares the same day). Seeded ONCE as a settings entry — only
  // while the note column is still null (never set); from then on it is
  // hers to edit or clear through updateSettings like any other
  // setting. The note drops off the Today panel automatically after
  // its note_until date (the Friday close it describes).
  const irenRows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "IREN"));
  const irenRow = irenRows[0];
  if (irenRow && irenRow.note == null) {
    await db
      .update(schema.tickerSettings)
      .set({
        note: "short 100 × $20 puts exp Fri Nov 13 — assignment below $20 at Fri close",
        noteUntil: "2026-11-13",
      })
      .where(eq(schema.tickerSettings.ticker, "IREN"));
  }

  // Level-audit corrections (2026-11-18, audit §5) applied to the LIVE
  // settings rows. The seed above only governs a fresh install; rows
  // already in the DB still carried the audited-bad levels, so they
  // are corrected here — surgically, and only while the row still
  // matches the audited fingerprint (the no-basis values present).
  // Shares, entry price, note-until and any other level the user has
  // saved are preserved exactly; once corrected, the fingerprint is
  // gone and this block never touches the row again.
  const near = (a: number, b: number) => Math.abs(a - b) < 0.005;
  const parseLevels = (raw: string): Level[] => {
    try {
      const parsed = JSON.parse(raw) as Level[];
      return Array.isArray(parsed) ? parsed.filter((l) => typeof l?.price === "number") : [];
    } catch {
      return [];
    }
  };
  const freshIren = irenRows[0];
  if (freshIren) {
    const levels = parseLevels(freshIren.levels);
    const badSingles = [23.34, 24.5, 24.28, 18.51];
    const hasBad = levels.some((l) => badSingles.some((v) => near(l.price, v))) || levels.some((l) => near(l.price, 15.23) && l.priceHi == null);
    let nextNote = freshIren.note;
    if (hasBad) {
      const out: Level[] = [];
      for (const l of levels) {
        if (badSingles.some((v) => near(l.price, v))) continue; // 23.34 / 24.50 / 24.28 / frozen 18.51 — out
        if (near(l.price, 15.23) && l.priceHi == null) {
          out.push(IREN_SUPPORT_ZONE); // the bare single becomes the zone it sat inside
          continue;
        }
        if (near(l.price, 17.16) && l.kind === "support") {
          out.push({ ...l, label: "Support — Nov 5, 2026 low · 1 touch (weak)" });
          continue;
        }
        if (l.kind === "breakeven") {
          out.push({ ...l, label: "Break-even — his cost basis" });
          continue;
        }
        out.push(l);
      }
      if (!out.some((l) => l.kind === "support" && l.priceHi != null)) out.push(IREN_SUPPORT_ZONE);
      if (!out.some((l) => l.kind === "breakeven")) out.unshift({ label: "Break-even — his cost basis", price: 22.46, kind: "breakeven" });
      await db
        .update(schema.tickerSettings)
        .set({ levels: JSON.stringify(out) })
        .where(eq(schema.tickerSettings.ticker, "IREN"));
    }
    // The settings note carried the trim rule keyed to the frozen
    // $18.51 — restate it on the zone: the trigger is a close below
    // the zone's low edge; a close inside the zone is tested, not
    // broken. The 15% share count is recomputed from the row's own
    // shares, and the rest of the note is preserved verbatim.
    if (nextNote != null && nextNote.includes("18.51")) {
      const trim = freshIren.shares != null ? ` ≈ ${Math.round(freshIren.shares * 0.15).toLocaleString("en-US")} sh` : "";
      let fixed = nextNote.replace(
        /close < \$18\.51[^·]*$/,
        `support zone $14.95–$16.09 (full-history cluster, 6 touches) — close below $14.95 w/ vol → trim 15%${trim} · a close inside the zone = tested, not broken`,
      );
      if (fixed === nextNote) fixed = nextNote.replaceAll("$18.51", "$14.95 (zone low)");
      nextNote = fixed;
    }
    if (nextNote !== freshIren.note) {
      await db.update(schema.tickerSettings).set({ note: nextNote }).where(eq(schema.tickerSettings.ticker, "IREN"));
    }
  }
  const qqqRows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "QQQ"));
  const freshQqq = qqqRows[0];
  if (freshQqq) {
    const levels = parseLevels(freshQqq.levels);
    const frozen = [658.21, 662.41, 680.89];
    const hasFrozen = levels.some((l) => frozen.some((v) => near(l.price, v))) || levels.some((l) => near(l.price, 608));
    if (hasFrozen) {
      const out: Level[] = [];
      for (const l of levels) {
        if (frozen.some((v) => near(l.price, v))) continue; // frozen Nov 6 pivot / R1 / SMA200 — they roll in fresh now
        if (near(l.price, 608)) {
          out.push(QQQ_BEAR_ZONE); // the bare single becomes the 6-touch zone it sat inside
          continue;
        }
        if (near(l.price, 647.05) && l.kind === "support") {
          out.push(QQQ_SUPPORT_ZONE);
          continue;
        }
        out.push(l);
      }
      if (!out.some((l) => l.priceHi === 610.15)) out.push(QQQ_BEAR_ZONE);
      if (!out.some((l) => near(l.price, 647.05))) out.unshift(QQQ_SUPPORT_ZONE);
      await db
        .update(schema.tickerSettings)
        .set({ levels: JSON.stringify(out) })
        .where(eq(schema.tickerSettings.ticker, "QQQ"));
    }
  }

  // Nov 25, 2026 position corrections — Ani confirmed these counts in
  // chat after the full-dashboard audit found the rows stale (IREN
  // still showed the pre-sale 10,109, QQQ showed 0, SNDK had no row).
  // IREN 8,514 sh (8,405 Individual + 109 HSA; the Nov 24 sale of
  // 1,095 sh @ $12.795 posted), QQQ 400 sh (Rollover), SNDK 755 sh
  // (355 Rollover + 400 Individual, rotation staging). Every write is
  // fingerprint-guarded so it lands exactly once and never overwrites
  // a later user edit: IREN only while the row still carries the
  // stale 10,109 count / note, QQQ only while it still reads 0,
  // SNDK only while no row exists.
  const irenPos = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "IREN")))[0];
  if (irenPos) {
    const patch: { shares?: number; note?: string; noteUntil?: string; levels?: string } = {};
    if (irenPos.shares === 10109) patch.shares = 8514;
    if (irenPos.note != null && irenPos.note.includes("10,109")) {
      // Same note, restated on the Nov 25 Plaid pull: counts and the
      // account split updated, IRE restated at 45,600, the trim share
      // count recomputed at 15% of 8,514; the unverified Nov 13 cash
      // figure is dropped rather than carried forward stale.
      patch.note =
        "Plaid verified Nov 25: 8,514 common — 8,405 Individual @ $22.46 + 109 HSA @ $19.97 · IRAs hold 45,600 IRE (2× ETF), no common · support zone $14.95–$16.09 (full-history cluster, 6 touches) — close below $14.95 w/ vol → trim 15% ≈ 1,277 sh · a close inside the zone = tested, not broken";
      patch.noteUntil = "2026-12-31";
    }
    // Pronoun correction (Ani is he/him, corrected 2026-11-21): the
    // break-even label still read "her cost basis".
    const lv = parseLevels(irenPos.levels);
    if (lv.some((l) => l.label.includes("her cost basis"))) {
      patch.levels = JSON.stringify(
        lv.map((l) => (l.label.includes("her cost basis") ? { ...l, label: l.label.replace("her cost basis", "his cost basis") } : l)),
      );
    }
    if (Object.keys(patch).length > 0) {
      await db.update(schema.tickerSettings).set(patch).where(eq(schema.tickerSettings.ticker, "IREN"));
    }
  }
  const qqqPos = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "QQQ")))[0];
  if (qqqPos) {
    const patch: { shares?: number; levels?: string } = {};
    if (qqqPos.shares === 0) patch.shares = 400;
    // The 647.05 "zone" whose high edge equalled its low edge becomes
    // the dated single it actually is (see QQQ_SUPPORT_ZONE).
    const lv = parseLevels(qqqPos.levels);
    if (lv.some((l) => near(l.price, 647.05) && l.priceHi != null && near(l.priceHi, 647.05))) {
      patch.levels = JSON.stringify(
        lv.map((l) => (near(l.price, 647.05) && l.priceHi != null && near(l.priceHi, 647.05) ? QQQ_SUPPORT_ZONE : l)),
      );
    }
    if (Object.keys(patch).length > 0) {
      await db.update(schema.tickerSettings).set(patch).where(eq(schema.tickerSettings.ticker, "QQQ"));
    }
  }
  const sndkRow = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "SNDK")))[0];
  if (!sndkRow) {
    await db.insert(schema.tickerSettings).values({ ticker: "SNDK", shares: 600, entryPrice: SNDK_ENTRY_PRICE, levels: "[]" });
  } else if (sndkRow.shares === 755) {
    // Dec 8, 2026 position correction: the Nov 25 seed carried the
    // statement's 755 sh (355 Rollover + 400 Individual); the
    // positions file of record (current-holdings.json, reconciled
    // from Schwab eConfirms) carries 600 sh, all Individual — the
    // count the Rotation donut already used while this row still
    // read 755 and the detail view's position line priced 755.
    // Fingerprint-guarded like the Nov 25 corrections above: lands
    // only while the row still reads exactly 755, never overwrites
    // a later user edit.
    await db.update(schema.tickerSettings).set({ shares: 600 }).where(eq(schema.tickerSettings.ticker, "SNDK"));
  }
  // SNDK cost basis (eConfirm-confirmed $94.3867, Dec 8 2026): fill
  // only while entryPrice is still null — never overwrite an edit.
  const sndkEntry = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "SNDK")))[0];
  if (sndkEntry && sndkEntry.entryPrice == null && SNDK_ENTRY_PRICE != null) {
    await db.update(schema.tickerSettings).set({ entryPrice: SNDK_ENTRY_PRICE }).where(eq(schema.tickerSettings.ticker, "SNDK"));
  }
  // Dec 16, 2026 audit corrections (fingerprint-guarded, land once):
  // SNDK 600 @ $94.3867 was sold Dec 14; the held lot is 700 @ $82.85
  // (Dec 15 re-entry) — the old basis flipped the detail P/L sign.
  // IREN entry/note/break-even still carried the Nov 25 basis after
  // the Dec 14 buy + Dec 15 sale. QQQ 400 sh is not held (Dad's
  // Rollover 100% cash since Dec 1) yet rendered "You hold 400 sh".
  const sndkDec = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "SNDK")))[0];
  if (sndkDec && sndkDec.entryPrice != null && SNDK_ENTRY_PRICE != null && near(sndkDec.entryPrice, 94.3867)) {
    await db.update(schema.tickerSettings)
      .set({ entryPrice: SNDK_ENTRY_PRICE, shares: sndkDec.shares === 600 ? 700 : sndkDec.shares })
      .where(eq(schema.tickerSettings.ticker, "SNDK"));
  }
  const irenDec = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "IREN")))[0];
  if (irenDec && irenDec.entryPrice != null && IREN_ENTRY_PRICE != null && near(irenDec.entryPrice, 22.46)) {
    const lv = parseLevels(irenDec.levels).map((l) =>
      l.kind === "breakeven" && near(l.price, 22.46)
        ? { ...l, label: "Break-even — his avg cost", price: IREN_ENTRY_PRICE }
        : l,
    );
    await db.update(schema.tickerSettings)
      .set({
        entryPrice: IREN_ENTRY_PRICE,
        levels: JSON.stringify(lv),
        note: irenDec.note != null && irenDec.note.includes("8,514") ? IREN_SETTINGS_NOTE : irenDec.note,
        noteUntil: irenDec.note != null && irenDec.note.includes("8,514") ? IREN_SETTINGS_NOTE_UNTIL : irenDec.noteUntil,
      })
      .where(eq(schema.tickerSettings.ticker, "IREN"));
  }
  const qqqDec = (await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, "QQQ")))[0];
  if (qqqDec && qqqDec.shares === 400) {
    await db.update(schema.tickerSettings).set({ shares: null }).where(eq(schema.tickerSettings.ticker, "QQQ"));
  }
}

async function loadSettings(ctx: Ctx): Promise<z.infer<typeof settingsSchema>[]> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.tickerSettings);
  return rows.map((r) => {
    let levels: Level[] = [];
    try {
      levels = (JSON.parse(r.levels) as Level[]).filter((l) => typeof l?.price === "number");
    } catch {
      levels = [];
    }
    return { ticker: r.ticker, shares: r.shares, entryPrice: r.entryPrice, levels, note: r.note ?? null, noteUntil: r.noteUntil ?? null };
  });
}

async function loadSnapshots(ctx: Ctx): Promise<Snapshot[]> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.snapshots);
  const out: Snapshot[] = [];
  for (const r of rows) {
    try {
      // Live valuations: the stored price is the last polled price,
      // so every serve recomputes the price-driven multiples from
      // it + the stored fundamentals (see applyLiveValuation). The
      // board, the watchlist snippets and the sector medians are
      // therefore always on the live basis, even between polls.
      out.push(applyLiveValuation(snapshotSchema.parse(JSON.parse(r.payload))));
    } catch {
      /* skip corrupt row */
    }
  }
  return out;
}

// Full OHLC points are stored inside the snapshot row's payload JSON under
// `points` — loadSnapshots' schema strips them for the list view; detail
// reads the raw row. `wkBars` holds real weekly OHLCV bars (260 weeks
// back to Nov 2021), stored ONLY for tickers that have grade markers:
// the provider caps DAILY history at the most recent ~260 bars, so the
// weekly series is the only chart history that reaches the earliest
// grade markers (KLAC back to 2022-10-03). Display-only.
// `moBars` holds real monthly OHLCV bars (back to Jan 2021, provider
// `interval: "1mo"` — probed 2026-11-08: 71 bars for MU), stored for
// marker tickers at refresh and lazily backfilled for any ticker on
// detail open: the Monthly chart is the one view where EVERY grade
// marker (2022–2025 included) resolves to its own bar by date. Also
// display-only — nothing else reads these bars.
async function loadRawPayload(ctx: Ctx, ticker: string): Promise<{ snap: Snapshot; points: Bar[]; wkPoints: { date: string; close: number }[]; wkBars: Bar[]; moBars: Bar[] } | null> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
  const row = rows[0];
  if (!row) return null;
  try {
    const raw = JSON.parse(row.payload) as { points?: Bar[]; wkPoints?: { date: string; close: number }[]; wkBars?: Bar[]; moBars?: Bar[] };
    return {
      snap: applyLiveValuation(snapshotSchema.parse(raw)),
      points: Array.isArray(raw.points) ? raw.points : [],
      wkPoints: Array.isArray(raw.wkPoints) ? raw.wkPoints.filter((w) => typeof w?.date === "string" && typeof w?.close === "number") : [],
      wkBars: Array.isArray(raw.wkBars) ? raw.wkBars.filter((b) => typeof b?.date === "string") : [],
      moBars: Array.isArray(raw.moBars) ? raw.moBars.filter((b) => typeof b?.date === "string") : [],
    };
  } catch {
    return null;
  }
}


// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------
const detailBarSchema = z.object({
  date: z.string(),
  open: z.number().nullable(),
  high: z.number().nullable(),
  low: z.number().nullable(),
  close: z.number().nullable(),
  volume: z.number().nullable(),
  ema9: z.number().nullable(),
  ema21: z.number().nullable(),
  ema50: z.number().nullable(),
  // Weekly bars only: the 200-period EMA of the weekly closes (Ani
  // watches the weekly 200 on her own charting platform — for IREN it
  // sits ~$23.50, matching an EMA200, not an SMA200). Null on daily /
  // monthly bars, and null on every weekly bar when the ticker has
  // fewer than 200 weekly bars of history — no partial line is ever
  // served. Chart-line only: never surfaced as a text value anywhere.
  ema200: z.number().nullable(),
});

// Live decision strip (Ani, 2026-12-06: "ensure the dashboard works
// like live decisions can be made on it"). For every HELD name (the
// ticker keys of hidden_files/current-holdings.json — the positions
// file of record), the detail payload carries a decision layer
// computed on EVERY serve from the SAME live price the chart's live
// line shows — the live regular price in the regular session, the
// extended session's trade (pre-market / after-hours / overnight)
// while one is live, the last regular close otherwise — and the
// name's zones + ATR14 read fresh from zones_trendlines.json (the
// payload above; a name the file does not carry gets NO strip —
// the layer is never computed from fallback zones).
//
// The rules are files/trim_context.py's, exactly (the ATR context
// gate Ani directed 2026-12-06):
//   * operative levels: the nearest support zone below the price
//     (the zone the price sits inside counts — tested-not-broken)
//     and the nearest strength (resistance) zone above;
//   * distance to that support in $ / % / ATR units (ATR14);
//   * level quality from touch counts: 1 = fragile, 2 = developing,
//     3+ = established;
//   * classification: WAIT (inside a zone = tested-not-broken, or
//     within PROXIMITY_ATR of an unbroken support, or simply no
//     sanctioned execution in play), TRIM_INTO_STRENGTH (the price
//     has actually ENTERED the overhead strength zone — inside it
//     or beyond it; proximity alone NEVER fires it, not even
//     within PROXIMITY_ATR of its near edge, and a falling price
//     below the zone is no strength — Ani's decision-label
//     discipline, 2026-12-08, which deliberately overrides
//     trim_context.py's resistance-proximity branch for every
//     displayed label; where the strength zone and the support
//     proximity band overlap, the support gate wins unless the
//     price has actually reached the strength zone — see the
//     precedence note in buildDecisionStrip),
//     and a confirmed-close break (last regular CLOSE below the
//     prior session's support) recorded in brokenClose as
//     INFORMATION ONLY since test #142 (2026-12-29) — it never
//     classifies as a trim; the call stays WAIT;
//   * the ATR-scaled 1-day expected range around the live price.
// The strip is recomputed per serve and the detail query is
// invalidated by the same 90-second refreshPrices poll that moves
// the chart's live line, so chip and distances move with the price;
// the payload carries the price's own session + timestamp so a
// stale price is always labelled, never passed off as live.
// ---------------------------------------------------------------------------


// The destination hook's fired destinations under a given arming:
// state keys "<SRC>|<DEST>|<as_of>" with fired=true whose as_of IS
// the risk-transfer state's current as_of. Returns the destination
// tickers (deduplicated, in state order). An unparseable state
// yields none — the row type is skipped silently.

const refreshSourcesResponse = z.object({
  ok: z.literal(true),
  refreshedAt: z.string(),
  deskCapturedAt: z.string().nullable(),
});

const dashboardResponse = z.object({
  snapshots: z.array(snapshotSchema),
  catalysts: z.array(z.object({ topic: z.string(), title: z.string(), source: z.string().nullable(), url: z.string().nullable(), publishedAt: z.string().nullable() })),
  settings: z.array(settingsSchema),
  earnings: z.array(z.object({ ticker: z.string(), eventDate: z.string(), label: z.string().nullable(), daysAway: z.number() })),
  // The Catalysts timeline (2026-12-09 audit): future entries only,
  // from company-verified earnings + the macro calendar, sorted
  // soonest-first by date then release time. The old mood line, the
  // main-board IREN scenarios and the VIX timing payload are GONE
  // from this response (2026-12-09 removals): the mood duplicated
  // the status pill + guard, the scenarios live in IREN's detail
  // view now, and no alert ever fired from the VIX timing layer.
  catalystTimeline: z.array(catalystEntrySchema),
  refreshedAt: z.string().nullable(),
  guard: z.object({ active: z.boolean(), eventActive: z.boolean(), reasons: z.array(z.string()) }),
  majorEvents: z.array(z.object({ eventDate: z.string(), endDate: z.string().nullable(), label: z.string(), daysAway: z.number(), guardEvent: z.boolean() })),
  grades: gradesSnapshotSchema.nullable(),
  strategyTrack: strategyTrackSchema.nullable(),
  hybrid33Track: hybrid33TrackSchema.nullable(),
  c5v3Track: c5v3TrackSchema.nullable(),
  desk: deskDocSchema.nullable(),
  today: todaySchema,
  buyCandidates: z.array(buyCandidateSchema),
  // Per-held-name live decision strips for the board's decision
  // chips — the SAME buildDecisionStrip computation the detail
  // view's strip serves (same values, same session tagging), keyed
  // by ticker, held names only (the ticker keys of
  // current-holdings.json). A held name the zones file does not
  // carry has no entry — never a computed substitute.
  decisionStrips: z.record(z.string(), decisionStripSchema),
  // POSITIONS list: actual holdings only from position_details
  // (IRE folded as tag, 1-share excluded) — never settings/notes.
  positions: z.array(z.object({
    ticker: z.string(), kind: z.string(), shares: z.number().nullable(),
    contracts: z.number().nullable(), strike: z.number().nullable(),
    expiry: z.string().nullable(), close: z.number().nullable(),
  })),
  // The Rotation donut payload (Ani, 2026-12-06): held-equity
  // allocation segments (shares positions from current-holdings.json's
  // position_details, priced off the board's own snapshots / the
  // zones file's verified closes), armed risk transfers
  // (drawdown brake removed 2026-12-14), and the #72 active-basket label — computed per serve
  // from the same fresh file reads as the decision chips, so it rides
  // the board's 90-second poll. Null when any position is
  // unpriceable: the visual hides rather than show wrong weights.
  rotation: rotationSchema.nullable(),
  // The main board's status pill (Ani, 2026-12-06): one state at the
  // very top of the board, composed per serve from the alert system's
  // own state files (risk-transfer-state.json + the VWAP hook's state
  // file) — see buildStatusPill. Never null: the calm default is
  // "Wait".
  statusPill: statusPillSchema,
  // The main board's action queue (Ani, 2026-12-06): rows only for
  // live action states (see buildActionQueue), composed per serve
  // from the same reads as the status pill and the decision strips.
  // Empty when nothing is actionable — the client then renders no
  // "Now" section at all; the absence is the signal.
  actionQueue: z.array(actionQueueRowSchema),
  // IRE's share count from current-holdings.json's structured
  // position_details (Ani, 2026-12-06 fold): IRE is a leveraged
  // product derived from IREN and has no standalone presence on the
  // board — IREN's holding card, detail view and Today tag carry it
  // as the small tag "IRE N shares" next to IREN's own share count.
  // Null when the holdings file carries no IRE shares position.
  ireShares: z.number().nullable(),
  // Sector (peer-group) valuation medians + per-peer multiples — the
  // sector's going rate each name's cheap/rich read is measured
  // against (see PEER_GROUPS). Empty until the first refresh with
  // valuation data lands.
  peerGroups: z.array(peerGroupSchema),
  // When the file-backed sources (Desk grades, grades snapshot, paper
  // tracks) were last re-checked against their source files — the
  // handler re-reads any source whose stored copy is over 3 minutes
  // old before serving, so this is the board's panel-freshness time.
  sourcesCheckedAt: z.string().nullable(),
});

// Last forming-bar aggregate served by getLiveSession, per ticker —
// the monotonic merge there (a cumulative session bar never
// un-trades) reads the previous serve from this map.
const liveSessionAgg = new Map<string, { date: string; open: number; high: number; low: number; close: number; volume: number | null }>();

// Branch + backtest gate storage (2026-12-29). Payload rows are the
// ChangeProposal record; evaluateChangeGate (shared compose) is the
// one verdict both the actions and the board render.
async function loadChangeProposals(ctx: Ctx): Promise<ChangeProposal[]> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.changeProposals).orderBy(asc(schema.changeProposals.id));
  const out: ChangeProposal[] = [];
  for (const row of rows) {
    try {
      out.push(changeProposalSchema.parse({ ...JSON.parse(row.payload), id: row.id }));
    } catch {
      // A malformed row never serves as a proposal.
    }
  }
  return out;
}

async function loadChangeProposal(ctx: Ctx, id: number): Promise<ChangeProposal> {
  const all = await loadChangeProposals(ctx);
  const found = all.find((p) => p.id === id);
  if (!found) throw new Error("No such change proposal.");
  return found;
}

async function saveChangeProposal(ctx: Ctx, proposal: ChangeProposal): Promise<void> {
  const db = ctx.db<typeof schema>();
  const { id, ...payload } = proposal;
  await db
    .update(schema.changeProposals)
    .set({ branch: proposal.branch, payload: JSON.stringify(payload), updatedAt: new Date() })
    .where(eq(schema.changeProposals.id, id));
  ctx.invalidateQueries();
}

export const Actions = {
  getDashboard: defineAction({
    description: "Returns the cached dashboard: all ticker snapshots with computed technicals, holdings settings/levels, catalysts, earnings dates, market mood, the catalyst guard state, QQQ-gated IREN scenarios, the live strategy state — test #72 subsector rotation, the system of record since the Nov 13, 2026 session, run forward on the challenger paper track (regime, basket weight w, value, return, drawdown and its ledger series vs SPY/QQQ, read verbatim from the challenger track's status.json/ledger.csv, never computed here) with the H3 paper value series as a benchmark line only — plus the continuing #33 plain-hybrid PARALLEL paper track's alongside state (running value, cumulative return, drawdown, session count, read verbatim from the hybrid33-paper-trading status.json/ledger.csv, never computed here; #33 did not stop when #72 took over) — the C5-V3 forward paper track (completed DeepSeek-tone grades, test #47: cash, total value, started state, first reset / judgement dates, sessions, open sleeve position and its ledger series, read verbatim from the c5v3 track's status.json/ledger.csv, never computed here) — and the stored grades snapshot (kept server-side as the record behind the earnings guard's name blocks; the board displays no local grades anywhere — Ani's 2026-11-11 directive: Desk grades only, no comparison). The board carries only the live strategy — the superseded 9/21 reclaim system (backtests, signal arrows, Best Buy/Sell ideas, rotation) was removed entirely. Also serves the Desk doc (current Desk grades for every name the daily computation grades — the tracker's 32 tracked names from its snapshot files, completed server-side from the same daily snapshot (grades.json daily_grades) for the names outside the tracker's universe, since the tracker itself is written from that snapshot; and when the daily run's close date is newer than the tracker snapshot's, the run itself is the current snapshot for every name it carries — its grades, its prior_grade-anchored transitions and its date become the doc's, so the board never serves an older evening's grades under an older date once the newer close run exists — the Desk plan date, per-name last Desk grade changes and the full per-name change history from the tracker snapshots, each name's grade-tenure start date — the first snapshot date of its current grade's unbroken run, never earlier than the first tracked snapshot — and the latest snapshot's changes — read verbatim from the tracker files, null when no snapshot has ever been stored) and the composed Today strip (latest Desk changes, each with the grading run's plain-language why — the factor(s) that changed vs the prior completed run, absent when prior factor data was not stored (legacy changes show with no why clause, never unavailable wording) — the live track's regime line, and the IREN position line from settings — shares plus the settings note while today is on or before its note-until date; each line empty/null when its data does not exist; the strip also carries ruleChanges — the grade crossings grading-rule changes caused on the current Desk snapshot's date (on the 2026-12-09 close: the soft-veto adoption — SNDK / MU / CRWV B → A — and the 2026-12-10 test #101 adoption removing the technical analyst — APLD / COHR / CORZ C → B, GOOGL / STX / WDC B → A, IREN C → B, CRWV / MU / SNDK A → A+), served from explicit annotations because the rebuilds' tracker re-baselines overwrote those names' prior grades, so ordinary change detection cannot be relied on to show or label them; empty on every other snapshot date), plus the VIX timing layer (verified ^VIX 10y Monday / intraday probabilities — gap +3.55% avg, open→close −1.49% avg, 93% spike-high rate, and the Fri≥30 Monday-down 68% cut — composed with the live ET session, the VIXY proxy and QQQ's zone/200-day position, all priced through the board's one live-price resolution so its VIXY/QQQ line never contradicts the cards; the windows and stats follow the panel's own day — the Monday arc and the Monday stats are served only on Monday-framed days (Monday, Friday, the weekend), other weekdays get their own session windows and no stats block; a timing/probability layer for WHEN/HOW to execute only, never a trigger), plus the buy-candidate list for the action panel: Desk A/A+ names only (below-A names are never buy candidates), each with its price-structure trigger (descending trendline from its own stored bars, the chart's own computation; no trendline = not listed — the calculated-pivot fallback was a coin-flip BUY, removed 2026-12-29), whether that trigger has confirmed on a close, its completed-close 5-session % move and straight-down-close streak (so an A/A+ grade never hides a falling price — MU A+ while dropping, 2026-12-29), and a state that is always waiting with the not-proven blocker first since Test #143 failed 2026-12-29 (split-corrected, memory removed, independently recomputed): no candidate prints BUY — not on a confirmed trigger, not when the catalyst guard lifts — until the buy rule passes a registered backtest through the branch gate with Ani's approval; other blockers (unconfirmed trigger, regime off, catalyst guard — elections / major policy inside their 5-trading-day window only; FOMC is context only since the 2026-12-02 test #89 verdict and never arms it; QQQ-vs-200-day/vol-spike downgrade removed with the drawdown brake 2026-12-14; earnings are context only) still ride along for context. Freshness: before serving, the handler re-reads the Desk doc and grades snapshot on every serve (completed grades only — an intraday provisional grades.json regeneration never replaces the last completed run, and a superseded same-day provisional transition is reconciled away so lastChanges always names a change into the current grade) and any other file-backed source (live track, #33 parallel track, C5-V3 track) whose stored copy is over 3 minutes old, and reports sourcesCheckedAt, so no panel waits for the 8am/8pm full refresh or lags the EOD grades run. Also serves decisionStrips: the detail view's live decision strip (buildDecisionStrip — the trim_context.py ATR gate: classification WAIT / TRIM INTO STRENGTH (a confirmed-close break is information only since test #142, 2026-12-29 — recorded in brokenClose, never a trim call), operative support with distance in ATR, touch quality, the price's own session tag) computed per serve for every held name (the ticker keys of current-holdings.json, read fresh on every serve together with zones_trendlines.json), keyed by ticker, so the board's held-name rows/cards carry the same decision chip as the detail strip; a held name the zones file does not carry has no entry. Each strip also carries the risk-transfer mechanism's LIVE armed step for that name when one exists (transfer: from hidden_files/risk-transfer-state.json on the same per-serve read path, attached only when liveRiskTransfers passes it — a real destination ticker, in force, at a price floor, with the catalyst guard off (destinations are OFF entirely until Test #143 passes — Test #144 failed both destination rules vs holding, 2026-12-29 — so no transfer attaches and the pill reads Hold, matching the engine note); a trim_to_cash arm (no eligible destination = hold), a guard-held or breakout arm, and an expired/undated arm attach nothing; null when no live entry names the ticker or the state file is missing/unreadable), which the board chip renders as a compact '→ DEST pct%' suffix. Also serves rotation: the main board's Rotation donut payload, scoped to the Individual account only (Ani, 2026-12-07 — that account holds no leveraged products) — held-equity allocation segments (one per shares position held in the Individual account, from current-holdings.json's structured position_details per-account `accounts` splits, priced off the board's own snapshots with the decision strip's live-price resolution, the zones file's verified last_close for held names the board carries no snapshot for; IREN counts at its 8,405 Individual shares, not the 8,514 all-account total, and IRE — held only in the Roth / Rollover accounts — is excluded entirely, never a segment and no longer folded into IREN; AVAV and any position of one share or fewer are likewise excluded entirely — never a segment, never folded into Other, never counted in the total (Ani, restated 2026-12-07); remaining positions under $1,000 fold into an Other slice; a Cash segment only when the holdings file carries a structured cash figure), every live armed risk transfer (drawdown brake removed 2026-12-14; trim-to-cash/expired arms excluded by liveRiskTransfers, read from the same state file), and the #72 rotation's active-basket label from the live track's stance — null when any in-scope position has no usable price, so the visual hides rather than show wrong weights. Also serves statusPill: the main board's single status indicator, composed per serve from the alert system's own state — a live armed transfer from risk-transfer-state.json ('Move pct% to DEST'), else a trim-to-cash arm as 'Hold — no eligible destination' (never 'Move to CASH'), else a VWAP extension the iren-vwap-fade-alerts hook actually fired today per its own state file, as a WATCH info-only pill (skipped silently when that file is unreadable — no VWAP is ever computed here — and shown only while IREN's decision strip classifies a strength trim, one call per name), else the calm default 'Wait — no action' (drawdown brake removed by Ani 2026-12-14); a risk-transfer state older than today's ET date is flagged stale with its as_of date so the pill renders muted + dated, and an arm older than the next-session window (or undated) has expired and renders nowhere. Also serves actionQueue: the main board's action queue, composed per serve from the same live action states (live armed transfers only — trim-to-cash/expired arms never queue — and decision-strip TRIM classifications from the reads above, the VWAP hook's fired-today state as a WATCH info-only row (legacy TAKE PROFIT retired Dec 29, 2026 — never a trim instruction) only while IREN's strip classifies a strength trim, the risk-transfer destination hook's fired state for a live arming's destination, and company-verified earnings dates from earnings_verified.json for a held, non-excluded name reporting on the next trading day, with the earnings-eve checker's own exclusions); each row is verb + ticker + the one essential number/label, priority-ordered and capped at 5, and the array is empty when nothing is actionable so the board renders no queue section at all. Also serves ireShares: IRE's share count from the holdings file's structured position_details (null when no IRE position exists), for the folded 'IRE 45,600 sh' tag on IREN's holding card, detail view and Today line — IRE is a leveraged product derived from IREN and has no standalone presence anywhere on the board (no snapshot, no watchlist row, no holding card, no donut segment, no decision chip).",
    request: z.object({}),
    response: dashboardResponse,
    privileged: [privileged.readGradesSnapshot, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readZonesTrendlines, privileged.readCurrentHoldings, privileged.readRiskTransferState, privileged.readVwapHookState, privileged.readEarningsVerified, privileged.readDestinationHookState, privileged.readCatalystCalendar],
    async handler(ctx): Promise<z.infer<typeof dashboardResponse>> {
      await ensureSeeds(ctx);
      // Freshness self-heal (Ani, 2026-11-12: nothing stale at any
      // time): re-read any file-backed source whose stored copy is
      // over 3 minutes old BEFORE serving, so a source update that
      // landed after the last full refresh — the evening Desk capture,
      // the desk nightly record, the C5-V3 track update — is on the
      // board at this load, not at tomorrow's 8am refresh.
      const sourcesCheckedAt = await syncFileSourcesIfStale(ctx, false);
      // First load after the grades wiring: if nothing is stored yet,
      // pull the current snapshot once so the Grades view is populated
      // without waiting for the next scheduled refresh.
      let grades = await loadGrades(ctx);
      if (!grades) {
        await syncGradesSnapshot(ctx);
        grades = await loadGrades(ctx);
      } else if (!grades.nameBlocks || Object.keys(grades.nameBlocks).length === 0 || grades.gradesEngine == null || grades.dailyGrades.length === 0) {
        // Stored snapshot predates the name_blocks wiring, the
        // completed-grades (DeepSeek tone) fields or the daily_grades
        // stances wiring (2026-12-09) — re-read grades.json once so
        // the per-name earnings guard, the tone freshness and the
        // analyst strip's stances / veto_cap are present.
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && (Object.keys(refreshed.nameBlocks ?? {}).length > 0 || refreshed.gradesEngine != null || refreshed.dailyGrades.length > 0)) grades = refreshed;
      }
      // Same lazy first-load pattern for the live strategy track.
      let strategyTrack = await loadStrategyTrack(ctx);
      if (!strategyTrack) {
        await syncStrategyTrack(ctx);
        strategyTrack = await loadStrategyTrack(ctx);
      } else if (strategyTrack.series.some((r) => !r.riskOn && r.basket == null)) {
        // Stored payload predates the per-session riskOn / basket
        // wiring (2026-12-10, rotation-performance chart): a risk-off
        // session's held basket is QQQ by the system's own rule, so a
        // null basket on one marks the stale shape — re-read the
        // track files once so the shading / switch markers are real.
        await syncStrategyTrack(ctx);
        const refreshed = await loadStrategyTrack(ctx);
        if (refreshed && !refreshed.series.some((r) => !r.riskOn && r.basket == null)) strategyTrack = refreshed;
      }
      // Same lazy first-load pattern for the C5-V3 forward track.
      let c5v3Track = await loadC5v3Track(ctx);
      if (!c5v3Track) {
        await syncC5v3Track(ctx);
        c5v3Track = await loadC5v3Track(ctx);
      }
      // Same lazy first-load pattern for the #33 parallel track.
      let hybrid33Track = await loadHybrid33Track(ctx);
      if (!hybrid33Track) {
        await syncHybrid33Track(ctx);
        hybrid33Track = await loadHybrid33Track(ctx);
      }
      // Same lazy first-load pattern for the DeepMatter Desk doc. When
      // the tracker files are missing/unreadable the sync is a no-op
      // and desk stays null — no Desk chips or lines anywhere. A
      // stored doc predating the transitions field (which the chart's
      // Desk markers derive from) is re-read once so it is present.
      let desk = await loadDesk(ctx);
      if (!desk || desk.transitions === undefined || desk.gradeSince === undefined || desk.tracked === undefined) {
        await syncDeskSnapshot(ctx);
        desk = (await loadDesk(ctx)) ?? desk;
      }
      const db = ctx.db<typeof schema>();
      const [snaps, settings, catRows, earnRows, logRows, majorRows] = await Promise.all([
        loadSnapshots(ctx),
        loadSettings(ctx),
        db.select().from(schema.catalysts).orderBy(asc(schema.catalysts.id)),
        db.select().from(schema.earnings),
        db.select().from(schema.refreshLog).orderBy(asc(schema.refreshLog.id)),
        db.select().from(schema.majorEvents),
      ]);
      const byTicker = new Map(snaps.map((s) => [s.ticker, s]));
      const qqq = byTicker.get("QQQ") ?? null;
      // Live catalyst guard for the whole board, computed BEFORE
      // the transfer composition below: while a guard event is
      // armed (chip law through Mon Jan 4, 2027) no rotation
      // destination may be named as a buy — the same WAIT Best
      // Buys shows (2026-12-29). Guard events are elections /
      // major policy ONLY (scope "all") inside their 5-trading-day
      // window; FOMC rows are context since test #89.
      const guard = buildGuard({
        majorRows,
        vixyChangePercent: byTicker.get("VIXY")?.changePercent ?? null,
        qqqPrice: qqq?.price ?? null,
        qqqSma200: qqq?.sma200 ?? null,
      });

      // Board decision chips (2026-12-06 follow-up): the detail
      // view's live decision strip, computed here for every HELD
      // name so the board's rows/cards carry the decision layer
      // without opening a name. The held set (current-holdings.json
      // keys) and the zones file are read fresh on every serve —
      // the same reads getTickerDetail makes — and buildDecisionStrip
      // is the one computation, run on the same stored snapshot the
      // board renders, so a chip can never disagree with the strip
      // in the name's detail view. A held name with no stored bars
      // or no zones-file entry gets no chip, never a substitute.
      const decisionStrips: Record<string, DecisionStrip> = {};
      let rotation: Rotation | null = null;
      // IRE's share count for IREN's folded tag (see the schema note);
      // set inside the holdings-read block below, null when the
      // holdings file carries no IRE shares position.
      let ireShares: number | null = null;
      let positions: ReturnType<typeof buildPositionsList> = [];
      // Status pill default — replaced inside the block below once the
      // alert state files are read; stays the calm "Wait" when neither
      // file yields a state.
      let statusPill: StatusPill = { kind: "wait", label: "Wait", stale: false, asOf: null };
      // Action queue default — replaced inside the block below once
      // the alert state files are read; stays empty (no "Now"
      // section renders) when no live action state exists.
      let actionQueue: ActionQueueRow[] = [];
      // Catalysts timeline default — replaced inside the block
      // below from the verified-earnings + macro-calendar reads.
      let catalystTimeline: CatalystEntry[] = [];
      {
        let held = new Set<string>();
        let holdingsPositions: { shares: Map<string, number>; individual: Map<string, number>; cash: number | null } = {
          shares: new Map(),
          individual: new Map(),
          cash: null,
        };
        let positionDetails = new Map<string, { kind: string | null; shares: number | null; expiry: string | null }>();
        let riskDoc: RiskTransferDoc | null = null;
        let holdingsContent: string | null = null;
        try {
          const hres = await ctx.executePrivileged(privileged.readCurrentHoldings, {});
          if (hres.found && hres.content) {
            held = parseHeldTickers(hres.content);
            holdingsPositions = parseHoldingsPositions(hres.content);
            positionDetails = parsePositionDetails(hres.content);
            ireShares = holdingsPositions.shares.get("IRE") ?? null;
            holdingsContent = hres.content;
          }
        } catch {
          /* holdings file unreadable → no chips, never guessed ones */
        }
        let zonesFile: { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null = null;
        try {
          const zres = await ctx.executePrivileged(privileged.readZonesTrendlines, {});
          if (zres.found && zres.content) zonesFile = parseZonesFile(zres.content);
        } catch {
          /* zones file unreadable → no chips */
        }
        // The zones file's close prices a held name with no board row (a
        // sold put), as the desk builder does; it read "$—" here.
        if (holdingsContent) {
          const closes = new Map([...(zonesFile?.tickers ?? [])].map(([t, z]) => [t, z.last_close] as [string, number]));
          positions = buildPositionsList(holdingsContent, closes);
        }
        // Risk-transfer state (Ani, 2026-12-06), read fresh on this
        // same per-serve path. Only a LIVE arm (liveRiskTransfers:
        // real destination, in force) may suffix a chip — a
        // trim-to-CASH arm is a hold and an expired/undated arm is
        // not an instruction (2026-12-29 conflicting-signals fix).
        // A missing/unreadable file leaves riskDoc null — chips
        // render with no suffix, never an error state.
        try {
          const rres = await ctx.executePrivileged(privileged.readRiskTransferState, {});
          if (rres.found && rres.content) {
            riskDoc = parseRiskTransferDoc(rres.content);
          }
        } catch {
          /* state file unreadable → no suffixes */
        }
        const liveTransfers = new Map(
          liveRiskTransfers(riskDoc, todayET(), { guardActive: guard.eventActive, zonesFile }).map((t) => [t.source, { dest: t.dest, pct: t.pct }]),
        );
        let analystStates = new Map();
        try {
          const ares = await ctx.executePrivileged(privileged.readDeltaAnalystState, {});
          if (ares.found && ares.content) analystStates = parseAnalystStates(ares.content);
        } catch { /* no analyst state yet */ }
        if (held.size > 0 && zonesFile) {
          for (const ticker of held) {
            const snap = byTicker.get(ticker);
            if (!snap) continue;
            const raw = await loadRawPayload(ctx, ticker);
            if (!raw) continue;
            const strip = buildDecisionStrip(buildZonesTrendlinesPayload(ticker, raw.points, zonesFile, { computedFallback: (pts) => computeZonesTrendlines(pts as Bar[]) }), snap);
            if (strip) {
              strip.transfer = liveTransfers.get(ticker) ?? null;
              strip.analyst = analystStates.get(ticker) ?? null;
              decisionStrips[ticker] = strip;
            }
          }
        }
        // Rotation donut: same fresh reads (holdings positions,
        // zones file, risk-transfer doc) + the board's snapshots and
        // the #72 track stance. Scoped to the INDIVIDUAL account
        // (Ani, 2026-12-07): positions are the per-account Individual
        // share counts, so IRE (Roth / Rollover only) is excluded
        // outright and IREN counts at that account's shares. Null when
        // any in-scope position is unpriceable — the visual hides
        // rather than show wrong weights. A missing risk-transfer
        // file leaves riskDoc null: the donut still renders, with
        // no brake and no arrows.
        rotation = buildRotation({
          positions: holdingsPositions.individual,
          cash: holdingsPositions.cash,
          byTicker,
          zonesFile,
          riskDoc,
          track: strategyTrack,
          guardActive: guard.eventActive,
        });
        // Status pill: composed from the risk-transfer doc just read
        // plus the VWAP hook's own state file (its recorded fire
        // times) — the alert system's own state, read on this same
        // per-serve path so the pill rides the board's 90-second
        // poll. An unreadable hook state simply removes the VWAP
        // state; no extension is ever computed here.
        let vwapState: { date: string; fireTimes: string[] } | null = null;
        try {
          const vres = await ctx.executePrivileged(privileged.readVwapHookState, {});
          if (vres.found && vres.content) vwapState = parseVwapHookState(vres.content);
        } catch {
          /* hook state unreadable → no VWAP pill state, never invented */
        }
        // Destination extension gate inputs (2026-12-16): live
        // destination price/prevClose from the board snapshots +
        // session VWAP from 1-minute bars (cached fetch). A missed
        // VWAP leaves the ATR/resistance/index legs to decide.
        const destinationQuotes = new Map<string, { price: number | null; prevClose: number | null; vwap: number | null }>();
        for (const t of liveRiskTransfers(riskDoc, todayET(), { guardActive: guard.eventActive, zonesFile })) {
          if (destinationQuotes.has(t.dest)) continue;
          const snap = byTicker.get(t.dest);
          let vwap: number | null = null;
          try {
            vwap = sessionVwap(await fetchYahooIntradayCached(t.dest, "1m", "1d"), todayET());
          } catch { /* VWAP leg absent, other gate legs stand */ }
          destinationQuotes.set(t.dest, { price: snap?.price ?? null, prevClose: snap?.prevClose ?? null, vwap });
        }
        // Drawdown brake removed by Ani 2026-12-14: no brake state.
        statusPill = buildStatusPill(riskDoc, vwapState, new Date(), {
          destinationQuotes,
          zonesFile,
          irenClassification: decisionStrips["IREN"]?.classification ?? null,
          guardActive: guard.eventActive,
        });
        // Action queue: composed from the SAME reads as the pill and
        // the strips above (risk-transfer doc, decision strips, VWAP
        // hook state) plus the two remaining alert-state files —
        // the destination hook's state and the company-verified
        // earnings dates. Each unreadable file removes only its own
        // row type, silently.
        let destinationFires: string[] = [];
        try {
          const dres = await ctx.executePrivileged(privileged.readDestinationHookState, {});
          if (dres.found && dres.content) destinationFires = parseDestinationFires(dres.content, riskDoc?.asOf ?? null);
        } catch {
          /* hook state unreadable → no destination rows */
        }
        let verifiedEarnings = new Map<string, string[]>();
        let verifiedFull: VerifiedEarning[] = [];
        try {
          const eres = await ctx.executePrivileged(privileged.readEarningsVerified, {});
          if (eres.found && eres.content) {
            verifiedEarnings = parseVerifiedEarnings(eres.content);
            verifiedFull = parseVerifiedEarningsFull(eres.content);
          }
        } catch {
          /* verified-dates file unreadable → no earnings-eve rows */
        }
        // Catalysts timeline (2026-12-09 audit): built per serve
        // from the SAME verified-earnings read above plus the macro
        // calendar file — future, verified entries only, sorted
        // soonest-first. An unreadable calendar leaves the verified
        // earnings standing alone; nothing is ever invented.
        let macroCal = { fomc: [] as string[], cpi: [] as string[], jobs: [] as string[], ppi: [] as string[] };
        try {
          const cres = await ctx.executePrivileged(privileged.readCatalystCalendar, {});
          if (cres.found && cres.content) macroCal = parseCatalystCalendar(cres.content);
        } catch {
          /* calendar unreadable → earnings-only timeline */
        }
        catalystTimeline = buildCatalystTimeline(verifiedFull, macroCal);
        actionQueue = buildActionQueue({
          decisionStrips,
          riskDoc,
          vwap: vwapState,
          destinationFires,
          verifiedEarnings,
          held,
          positionDetails,
          zonesFile,
          destinationQuotes,
          guardActive: guard.eventActive,
        });
      }

      // The mood line and the main-board IREN scenarios are REMOVED
      // (2026-12-09): the mood duplicated the status pill + guard +
      // QQQ strip; the scenarios live in the ticker detail now. The
      // guard below still reads VIXY / QQQ's 200-day from the same
      // snapshots.
      // (Guard computed above, before the transfer composition —
      // it gates rotation destinations as well as Best Buys.)
      const mergedEarnings = mergeEarnings({ earnRows, nameBlocks: grades?.nameBlocks, nameOf: (t) => byTicker.get(t)?.name ?? null, shortName: shortCompanyName });

      // Today strip — composed by the shared buildToday (same code
      // the desk runs), each line present only when its data exists.
      const irenSettings = settings.find((s) => s.ticker === "IREN");
      const today = buildToday({
        desk,
        strategyTrack,
        irenSettings: irenSettings
          ? { shares: irenSettings.shares, note: irenSettings.note, noteUntil: irenSettings.noteUntil }
          : null,
      });

      // Buy candidates — Desk A / A+ only (see buyCandidateSchema).
      // Triggers come from each name's own stored bars via the same
      // zones/trendlines + calculated-levels code the chart uses.
      // Excluded: only IREN and QQQ, the two names with their own
      // dedicated rows in the action panel (the position row and the
      // regime-gate row). Other held names with a settings row (SNDK,
      // held since the Nov 2026 rotation staging) stay listed — the
      // candidate row is the board's "add more?" surface for them,
      // and they have no dedicated row to duplicate.
      // Shared regime derivation: VOL + ledger riskOn is risk-on,
      // matching the rotation donut (strategy.ts regimeOnOf).
      const regimeOn = regimeOnOf(strategyTrack) ?? false;
      const pointsByTicker = new Map<string, Bar[]>();
      if (desk) {
        await Promise.all(
          Object.entries(desk.grades)
            .filter(([, g]) => g === "A" || g === "A+")
            .map(async ([ticker]) => {
              const raw = await loadRawPayload(ctx, ticker);
              if (raw) pointsByTicker.set(ticker, raw.points);
            }),
        );
      }
      const buyCandidates = buildBuyCandidates({ deskGrades: desk?.grades ?? null, byTicker, pointsByTicker, regimeOn, guard });

      const lastLog = logRows[logRows.length - 1];
      return {
        snapshots: snaps.sort((a, b) => a.tier - b.tier || b.score - a.score),
        catalysts: catRows.map((c) => ({ topic: c.topic, title: c.title, source: c.source, url: c.url, publishedAt: c.publishedAt })),
        settings,
        earnings: mergedEarnings,
        catalystTimeline,
        refreshedAt: lastLog ? lastLog.at.toISOString() : null,
        guard,
        // Upcoming only (2026-12-09 fix): the old >= -7 window kept
        // a decided event (the Dec 9 FOMC) in the served catalyst
        // payload for a week after it passed. Strictly future, the
        // same rule as the timeline and the detail's next catalyst.
        majorEvents: buildMajorEvents(majorRows),
        grades,
        strategyTrack,
        hybrid33Track,
        c5v3Track,
        desk,
        today,
        buyCandidates,
        decisionStrips,
        positions,
        rotation,
        statusPill,
        actionQueue,
        ireShares,
        peerGroups: buildPeerGroups(snaps),
        sourcesCheckedAt,
      };
    },
  }),

  getTickerDetail: defineAction({
    description: "Returns one ticker's chart payload for the live strategy only: daily candles (~1 year) with per-bar 9/21/50 EMAs, weekly candles (for tickers with grade markers the real weekly bars back to Nov 2021 so the earliest grade markers render; every ticker's weekly bars also carry the 200-period weekly EMA — computed over the deep weekly history back to Jan 2021, lazily fetched and persisted for any ticker whose stored weekly series is under 200 bars, and null on every bar when fewer than 200 weekly bars exist, so no partial line is ever drawn; the EMA200 value is chart-line only and never appears as text), monthly candles (real 1mo bars back to Jan 2021, lazily backfilled and persisted on first open — the one series where every grade marker resolves, since daily history is capped at ~260 bars), its levels (for IREN/QQQ: the user's saved zones / dated extremes / cost basis merged with rolling calculated pivots and the rolling 200-day SMA, recomputed fresh on every serve; calculated from its own data otherwise — a saved level may be a zone carrying priceHi, its high edge, with price as the low edge / decision trigger), the daily grade markers for this ticker (Buy/Hold/Sell session actions from grade_markers_daily.json, each resolved to its daily, weekly and monthly bar date — markers position BY DATE at the bar's own close, the file price is Adj Close reference only), the grade reset state (last/next reset, secondary — grading itself is daily), the live catalyst-guard state, and the NEXT if-then actionable box (its support/resistance rungs taken from the zones file's zones when the file carries the name — support zones at their low edge, resistance zones at their high edge — so the box can never contradict the decision strip over a superseded saved level; the pivot, break-even and reference rungs still come from the merged saved/rolling levels). Markers merge two read-only sources: the daily sleeve's actual trades from grade_markers_daily.json (Buy/Hold/Sell, the anchor, unchanged) and the Desk grade-transition markers derived server-side from the Desk tracker snapshot history — exactly one neutral GradeChange marker per recorded Desk grade change for the name, dated by that snapshot's captured_at date, priced at that session's close from the bar series, carrying the NEW Desk grade letter as its label and the neutral reason 'Desk grade changed to <letter> — Desk snapshot <date>'; there is no Desk history before the 2026-11-11 baseline, so a name with no recorded Desk change carries no grade markers, and nothing is ever backfilled from the local grading files. Desk markers are never emitted as Buy/Sell/Trim and carry no trade-action framing. The superseded 9/21 reclaim system (signal arrows, backtests, strategy panel) was removed entirely. The payload also carries zonesTrendlines: the ticker's support/resistance zones and trendlines read VERBATIM from the live system's zones_trendlines.json on every serve (daily zones from full history, weekly/monthly zones from those timeframes' own bars, trendlines with active/broken status, plus the file's weekly-trend read and its daily pivot levels pivotsDay {p, s1, s2, date} verbatim — the congestion-support-gap framing, 2026-12-17: when the first daily support zone's top is >10% below the last close, the detail view and the actionable box name the nearer downside levels first (daily pivot levels below the close and the weekly inside zone's low, near-duplicates stated once) and label the far zone the deeper floor only, never the first/only downside; a normal name is unchanged) — the same zones the watchlist alerts and daily notes use, with the file's own ranges and touch counts; a name the file does not carry falls back to zones computed from its stored bars and the payload's source field says 'computed'. The payload also carries the file's per-ticker recorded sell targets (Ani-recorded only — IREN's $21 first sell target; empty for every other name, never derived from market data), which the chart draws as labelled target lines. It also carries decisionStrip for held names (the ticker keys of hidden_files/current-holdings.json, read fresh on every serve): the live decision layer computed per serve from the same live price the chart's live line shows (live regular price, or the live extended session's trade, or the last regular close when no session is live — always with its session and the print's own time) and the zones file's zones / ATR14, implementing files/trim_context.py's ATR gate with Ani's decision-label discipline on top — the operative support and strength zones around the live price, distance to support in $ / % / ATR units, touch-count quality (1 touch fragile, 3+ established), the WAIT / TRIM INTO STRENGTH classification (a confirmed-close break below the prior session's support is information only since test #142, 2026-12-29 — brokenClose records it, it never classifies as a trim; TRIM INTO STRENGTH only when the price has actually entered the strength zone, never on proximity alone), and the ATR-scaled 1-day expected range; null for names not held or not carried by the zones file. For IREN it also carries ireShares — IRE's share count from current-holdings.json — for the folded 'IRE 45,600 sh' tag on IREN's position line (IRE itself is not a served ticker: it has no snapshot, so its detail request returns found:false exactly like any non-served ticker). It also carries nextCatalyst: the name's next earnings or the next major market event (whichever is first) with its distance in trading days. It also carries the name's Desk grade (every name the daily computation grades; the tracker's names from its snapshot history, the rest completed from the same daily snapshot) with the Desk plan date, its most recent Desk grade change with the recorded why (the factor(s) that changed; absent when not stored — legacy changes show with no why clause, never unavailable wording), and its grade tenure (the date the current grade began within tracked history and its whole-day span to the latest capture; null when tenure cannot be computed), read verbatim from the tracker files — null for ungraded names or when no Desk snapshot exists. It also carries the analyst breakdown for names the daily grades run carries: the run's grade and soft-veto cap plus one plain-language reason sentence per analyst — four analysts since the 2026-12-10 test #101 adoption removed the technical analyst from the live grade (fundamental = the last reported quarter's figures from the tone layer's release record; value = EV / fwd sales against the peer bars' own average; rotation = the trailing 1-month return against its peer basket's median; sentiment = the DeepSeek tone reader's own summary of the last scored earnings release, read from tone_layer_deepseek on this serve) — no vote codes and no conviction number are served for the strip.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readZonesTrendlines, privileged.readCurrentHoldings, privileged.readScenarioLog, privileged.readToneRelease],
    response: z.object({
      found: z.boolean(),
      snapshot: snapshotSchema.nullable(),
      bars: z.array(detailBarSchema),
      weeklyBars: z.array(detailBarSchema),
      monthlyBars: z.array(detailBarSchema),
      zonesTrendlines: zonesTrendlinesSchema.nullable(),
      // Live decision strip for HELD names (the ticker keys of
      // hidden_files/current-holdings.json): computed per serve from
      // the same live price the chart's live line shows and the
      // zones file's zones / ATR14, implementing
      // files/trim_context.py — operative support / strength zones,
      // distance to support in $ / % / ATR, touch-count quality, the
      // WAIT / TRIM INTO STRENGTH classification (a confirmed-
      // close break is brokenClose information only since test
      // #142, never a trim), and
      // the ATR-scaled 1-day expected range. Null for names not
      // held or not carried by the zones file.
      decisionStrip: decisionStripSchema.nullable(),
      // IRE's share count (current-holdings.json position_details),
      // served ONLY on IREN's detail: IRE is a leveraged product
      // derived from IREN and has no detail view of its own (it is
      // not a served ticker — it has no snapshot, so a request for
      // it returns found:false exactly like any non-served ticker);
      // IREN's position line carries it as the tag "IRE N shares".
      // Null for every other ticker and when no IRE position exists.
      ireShares: z.number().nullable(),
      // The next dated catalyst for this name — its own next earnings
      // or the next major market event, whichever lands first — with
      // its distance in TRADING days, so the chart can show the
      // decision deadline (2026-12-06 timing pass). Null when neither
      // source carries a future date.
      nextCatalyst: z.object({ label: z.string(), date: z.string(), tradingDays: z.number() }).nullable(),
      levels: z.array(levelSchema),
      levelsSource: z.string(),
      actionable: actionableSchema.nullable(),
      settings: settingsSchema.nullable(),
      liveGuard: z.string().nullable(),
      liveDowngrade: z.string().nullable(),
      earningsBlock: z.string().nullable(),
      gradeMarkers: z.array(
        gradeMarkerSchema.extend({
          barDate: z.string().nullable(),
          weekBarDate: z.string().nullable(),
          monthBarDate: z.string().nullable(),
          origin: z.enum(["sleeve", "desk", "history"]),
          grade: z.string().nullable(),
          fromGrade: z.string().nullable(),
          conviction: z.number().nullable(),
          gradeLabel: z.string().nullable(),
          // Factor(s) that changed for a Desk grade change (Ani,
          // 2026-12-22); null when not recorded.
          why: z.string().nullable(),
        }),
      ),
      gradeState: z.object({ lastReset: z.string().nullable(), nextReset: z.string().nullable() }).nullable(),
      gradeTimeline: z.array(z.object({ date: z.string(), grade: z.string(), origin: z.enum(["history", "desk"]) })),
      // This name's sector (peer group) with the sector median
      // multiples and every peer's multiples — the sector read for the
      // valuation section. Null for ETFs / ungrouped names.
      valuationPeerGroup: peerGroupSchema.nullable(),
      // The key levels drawn on the chart — derived from the SAME
      // `levels` rows the NEXT box and the levels list use (see
      // buildChartLevels), so chart and text never disagree. Every
      // name with bars carries at least its calculated pivot / R1 /
      // S1, so coverage is the whole book, not a subset.
      chartLevels: z.array(levelSchema),
      // DeepMatter Desk grade for this name (tracked names only): the
      // current Desk grade, the Desk plan date, and the name's most
      // recent Desk grade change from the tracker snapshot history
      // (null when no change is on record). Null entirely when the
      // name is untracked or no Desk snapshot has ever been stored.
      desk: z
        .object({
          grade: z.string(),
          deskAsOf: z.string().nullable(),
          change: deskChangeSchema.nullable(),
          // Grade tenure for this name: the ET date the current grade
          // began (within tracked history) and its whole-day span to
          // the Desk doc's capture date. Both null when tenure cannot
          // be computed — the client then shows the grade alone.
          gradeSince: z.string().nullable(),
          tenureDays: z.number().nullable(),
        })
        .nullable(),
      // The daily run's analyst breakdown for this name (grades.json
      // daily_grades via the cached grades snapshot): the run's
      // grade, the soft-veto cap and the snapshot's tone-stale flag,
      // plus ONE plain-language reason sentence per analyst
      // (composed server-side from served facts — see the analyst
      // reasons block; the strip shows no vote codes and no
      // conviction number). Null when the daily run does not carry
      // the name. Additive to the Desk grade — never a second
      // grade display.
      analyst: z
        .object({
          grade: z.string(),
          vetoCap: z.string().nullable(),
          toneStale: z.boolean(),
          // Grade action for look-through funds only (DRAM Hold /
          // SMH Wait); null for every other name.
          action: z.string().nullable(),
          reasons: analystReasonsSchema,
        })
        .nullable(),
      // Scenario simulation — present only for a current Individual-
      // account share holding (live holdings gate, see
      // scenarioSimSchema); null for every other name.
      scenarioSim: scenarioSimSchema.nullable(),
      // Position header for a held name — shares/contracts + recorded
      // cost basis from current-holdings.json position_details, the
      // SAME buildPositionHeaders the desk snapshot carries
      // (positionHeaders), so the artifact detail's "You hold …"
      // line matches the desk for every held name, including one
      // with no seeded settings row (DRAM, 2026-12-17: without this
      // the artifact showed no share count while the desk did).
      // Null when the holdings file carries no position for the name.
      positionHeader: z
        .object({
          ticker: z.string(),
          kind: z.string(),
          shares: z.number().nullable(),
          contracts: z.number().nullable(),
          strike: z.number().nullable(),
          expiry: z.string().nullable(),
          avgCost: z.number().nullable(),
          close: z.number().nullable(),
          pctVsCost: z.number().nullable(),
          value: z.number().nullable(),
          bookValue: z.number(),
          pctBook: z.number().nullable(),
          equalRiskPct: z.number().nullable(),
          equalRiskNowPct: z.number().nullable(),
        })
        .nullable(),
    }),
    async handler(ctx, args) {
      await ensureSeeds(ctx);
      const ticker = args.ticker.toUpperCase();
      // Grade markers: serve the stored doc; pull it once on first use
      // when nothing is stored yet (same pattern as the grades snapshot).
      let markerDoc = await loadGradeMarkers(ctx);
      if (!markerDoc) {
        await syncGradeMarkers(ctx);
        markerDoc = await loadGradeMarkers(ctx);
      }
      // Per-name grade-action history: same lazy first-load pattern.
      let historyDoc = await loadGradeActionsHistory(ctx);
      if (!historyDoc) {
        await syncGradeActionsHistory(ctx);
        historyDoc = await loadGradeActionsHistory(ctx);
      }
      // Uniform backfill is reset-cadence by design (54 entries);
      // no reset-era repair — freshness rule below re-reads the file.
      // Freshness rule (2026-11-12): the markers + history files are
      // regenerated by the 07:39 / 19:39 grades jobs — a stored copy
      // over 3 minutes old is re-read so the chart's sleeve markers
      // and session enrichment follow the current files, not the last
      // full refresh's.
      {
        const db = ctx.db<typeof schema>();
        const [markerRows, historyRows] = await Promise.all([
          db.select().from(schema.gradeMarkerSnapshots).orderBy(asc(schema.gradeMarkerSnapshots.id)),
          db.select().from(schema.gradeActionHistorySnapshots).orderBy(asc(schema.gradeActionHistorySnapshots.id)),
        ]);
        const lastMarker = markerRows[markerRows.length - 1];
        const lastHistory = historyRows[historyRows.length - 1];
        const markerStale = !lastMarker || Date.now() - lastMarker.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS;
        const historyStale = !lastHistory || Date.now() - lastHistory.fetchedAt.getTime() > SOURCE_SYNC_MAX_AGE_MS;
        if (markerStale || historyStale) {
          if (markerStale) await syncGradeMarkers(ctx);
          if (historyStale) await syncGradeActionsHistory(ctx);
          markerDoc = (await loadGradeMarkers(ctx)) ?? markerDoc;
          historyDoc = (await loadGradeActionsHistory(ctx)) ?? historyDoc;
        }
      }
      // Grades sync on every detail serve too (2026-12-15 no-lag
      // rule): the analyst strip must read the same completed run
      // the board's Desk grade came from. Provisional intraday
      // regenerations are refused inside syncGradesSnapshot.
      await syncGradesSnapshot(ctx);
      let gradesSnap = await loadGrades(ctx);
      if (!gradesSnap) {
        gradesSnap = await loadGrades(ctx);
      } else if (!gradesSnap.nameBlocks || Object.keys(gradesSnap.nameBlocks).length === 0) {
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && Object.keys(refreshed.nameBlocks ?? {}).length > 0) gradesSnap = refreshed;
      }
      // Stored snapshot predates the daily_grades stances wiring
      // (2026-12-09) — re-read grades.json once so the analyst strip
      // has its stances / veto_cap.
      if (gradesSnap && gradesSnap.dailyGrades.length === 0) {
        await syncGradesSnapshot(ctx);
        const refreshed = await loadGrades(ctx);
        if (refreshed && refreshed.dailyGrades.length > 0) gradesSnap = refreshed;
      }
      const gradeState =
        gradesSnap || markerDoc
          ? { lastReset: gradesSnap?.lastReset ?? markerDoc?.lastReset ?? null, nextReset: gradesSnap?.nextReset ?? null }
          : null;
      // Desk doc: same lazy first-load pattern as the grades snapshot,
      // plus a one-time re-read when the stored doc predates the
      // transitions field the Desk chart markers derive from, plus the
      // freshness rule — a stored copy over 3 minutes old is re-read
      // from the tracker files so an open chart never shows a Desk
      // grade (or misses a Desk transition marker) the source has
      // already superseded.
      // Desk doc syncs on every detail serve (2026-12-15 no-lag
      // rule, same as getDashboard): header grade, last change and
      // chart markers all read the freshest completed run, and
      // loadDesk reconciles any superseded provisional transition.
      await syncDeskSnapshot(ctx);
      const deskDoc = await loadDesk(ctx);
      const deskGrade = deskDoc?.grades[ticker] ?? null;
      const deskSince = deskDoc?.gradeSince?.[ticker] ?? null;
      const deskTenureDays =
        deskDoc?.capturedAt && deskSince
          ? Math.round((Date.parse(deskDoc.capturedAt.slice(0, 10)) - Date.parse(deskSince)) / 86400000)
          : null;
      const desk =
        deskDoc && deskGrade != null
          ? {
              grade: deskGrade,
              deskAsOf: deskDoc.deskAsOf,
              change: deskDoc.lastChanges[ticker] ?? null,
              gradeSince: deskSince,
              tenureDays: deskTenureDays != null && deskTenureDays >= 0 ? deskTenureDays : null,
            }
          : null;
      const raw = await loadRawPayload(ctx, ticker);
      if (!raw) {
        return {
          found: false,
          snapshot: null,
          bars: [],
          weeklyBars: [],
          monthlyBars: [],
          zonesTrendlines: null,
          decisionStrip: null,
          ireShares: null,
          nextCatalyst: null,
          levels: [],
          levelsSource: "none",
          actionable: null,
          settings: null,
          liveGuard: null,
          liveDowngrade: null,
          earningsBlock: null,
          gradeMarkers: [],
          gradeTimeline: [],
          gradeState,
          desk,
          valuationPeerGroup: null,
          chartLevels: [],
          analyst: null,
          scenarioSim: null,
          positionHeader: null,
        };
      }
      const { points } = raw;
      let snap = raw.snap;
      // Valuation backfill: a snapshot stored before the valuation
      // wiring (or one whose refresh hit a Yahoo outage) carries no
      // multiples — fetch this name's set on first open and persist
      // it into the stored payload, the same lazy pattern as the
      // weekly / monthly bar backfills below.
      if (snap.valuationAsOf == null) {
        try {
          const valMap = await fetchYahooValuations([ticker]);
          const v = valMap.get(ticker);
          if (v) {
            const backfillAt = new Date().toISOString();
            snap = applyLiveValuation({ ...snap, ...v, valuationAsOf: backfillAt, valuationLiveAt: backfillAt });
            try {
              const dbv = ctx.db<typeof schema>();
              const rowsV = await dbv.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
              const rowV = rowsV[0];
              if (rowV) {
                const payloadObj = JSON.parse(rowV.payload) as Record<string, unknown>;
                Object.assign(payloadObj, v, { valuationAsOf: backfillAt, valuationLiveAt: backfillAt });
                await dbv
                  .update(schema.snapshots)
                  .set({ payload: JSON.stringify(payloadObj) })
                  .where(eq(schema.snapshots.ticker, ticker));
              }
            } catch {
              /* persistence is best-effort; this response already has the multiples */
            }
          }
        } catch {
          /* valuation is a bonus layer; the detail view carries on without it */
        }
      }
      const settings = (await loadSettings(ctx)).find((s) => s.ticker === ticker) ?? null;
      const { levels, levelsSource } = levelsForTicker(settings, snap, points);

      const closes = points.map((p) => p.close ?? 0);
      const e9 = emaSeries(closes, 9);
      const e21 = emaSeries(closes, 21);
      const e50 = emaSeries(closes, 50);
      const bars = points.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: e9[i] ?? null,
        ema21: e21[i] ?? null,
        ema50: e50[i] ?? null,
        ema200: null,
      }));
      // Zones + trendlines for the chart: read VERBATIM from the live
      // system's zones_trendlines.json (Ani's level-provenance rule —
      // zone values come fresh from that file, and its full-history
      // ranges / touch counts cannot be reproduced from this
      // dashboard's ~260 stored bars). Read on every serve so the
      // chart can never carry a stale copy; a name the file does not
      // carry falls back to the locally computed nearest zones and
      // the payload's source field says so.
      let zonesFile: { generatedAt: string | null; tickers: Map<string, ZonesFileEntry> } | null = null;
      try {
        const zres = await ctx.executePrivileged(privileged.readZonesTrendlines, {});
        if (zres.found && zres.content) zonesFile = parseZonesFile(zres.content);
      } catch {
        /* zones file unreadable → computed fallback below */
      }
      const zonesTrendlines = buildZonesTrendlinesPayload(ticker, points, zonesFile, { computedFallback: (pts) => computeZonesTrendlines(pts as Bar[]) });
      const db = ctx.db<typeof schema>();
      const qqqRaw = await loadRawPayload(ctx, "QQQ");
      // Catalyst guard inputs: major events (all tickers) + this
      // ticker's earnings, for the live guard state below.
      const [majorRows, earnRows] = await Promise.all([db.select().from(schema.majorEvents), db.select().from(schema.earnings)]);

      // Catalyst guard (today) — elections / major policy ONLY
      // (scope "all" rows inside their 5-trading-day window; Ani's
      // guard definition, amended 2026-11-11: earnings are NOT part
      // of it; amended 2026-12-02 per test #89: FOMC is context only
      // and never arms it — its rows are scope "context"). The
      // No STRONG downgrade exists (brake removed 2026-12-14).
      // Earnings live in their own field below and are never
      // presented as arming this guard either.
      const liveGuard = buildLiveGuard(majorRows);
      const vixyRaw = await loadRawPayload(ctx, "VIXY");
      const liveDowngrade = buildLiveDowngrade({ vixyChangePercent: vixyRaw?.snap.changePercent ?? null, qqqPrice: qqqRaw?.snap.price ?? null, qqqSma200: qqqRaw?.snap.sma200 ?? null });
      const earningsBlock = buildEarningsBlock({ ticker, nameBlocks: gradesSnap?.nameBlocks, earnRows });
      const nextCatalyst = buildNextCatalyst({ ticker, earnRows, majorRows });
      const actionable = buildActionable(snap, actionableLevelsFor(levels, zonesTrendlines), qqqRaw?.snap ?? null, settings?.shares != null && settings.shares > 0, liveGuard, liveDowngrade);

      // Weekly CHART bars: weekly candles aggregated from the stored
      // daily bars (~52 weeks) are the fallback; when real weekly bars
      // are stored (tickers with grade markers — 260 weeks back to Nov
      // 2021) they carry the chart, so grade markers from 2022–2025
      // have a bar to sit on — the daily provider window (260 bars from
      // 2025-10-27) can never reach them. Display EMAs are computed on
      // the chart series.
      const weeklyPoints = aggregateWeekly(points);
      // Lazy backfill: the stored wkBars only exist once a refresh has
      // run with the marker-aware code, so a detail view opened before
      // that refresh (or on an install whose refresh predates the
      // markers) would serve only the ~54 aggregated weeks and every
      // pre-window marker would resolve to no bar. When this ticker has
      // markers older than the stored weekly series reaches, fetch the
      // deep weekly bars on demand (same call refreshDashboard makes),
      // use them for this response, and persist them into the snapshot
      // payload so later loads and refreshes keep them.
      // Merged chart markers for this ticker: the sleeve's actual
      // trades (grade_markers_daily.json — the anchor, served unchanged)
      // enriched with their session grades, the Desk grade-transition
      // markers derived from the tracker snapshot history (one per
      // recorded Desk grade change for this name), and historical
      // grade-change chips from the completed-grades history file
      // (2026-12-15: the tracker carried only 32 names from its
      // 2026-11-11 baseline, so most names showed no grade history
      // at all). History chips fill only the span the tracker cannot
      // speak for — before the baseline for tracked names, every
      // date for merged names it never carried — so they can never
      // contradict a Desk transition. Sorted by date; resolved onto
      // bars below.
      const sleeveMarkers = markerDoc?.markersByTicker[ticker] ?? [];
      const historyEntries = historyDoc?.actionsByTicker[ticker] ?? [];
      const isTracked = deskDoc?.tracked == null || deskDoc.tracked.includes(ticker);
      const mergedMarkers: ChartMarker[] = mergeGradeMarkers(
        enrichSleeveMarkers(sleeveMarkers, historyEntries),
        deriveDeskTransitions(deskDoc?.transitions?.[ticker] ?? [], points),
        deriveHistoryGradeChanges(historyEntries, isTracked ? DESK_BASELINE_DATE : undefined, ticker),
      );
      let chartWkBars = raw.wkBars;
      const tickerMarkers = mergedMarkers;
      if (tickerMarkers.length > 0) {
        const earliestMarker = tickerMarkers.reduce((min, m) => (m.date < min ? m.date : min), tickerMarkers[0]!.date);
        const storedFirst = chartWkBars.length > weeklyPoints.length ? chartWkBars[0]?.date : weeklyPoints[0]?.date;
        if (storedFirst == null || earliestMarker < storedFirst) {
          try {
            const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
            let fetched: Bar[] = (wkFull.content.instrument?.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            if (fetched.length === 0) {
              // Fallback source for symbols the managed resolver misses.
              const y = await fetchYahoo(ticker, "1wk", "10y");
              if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
            }
            if (fetched.length > 0 && fetched[0]!.date <= earliestMarker) {
              chartWkBars = fetched;
              try {
                const db2 = ctx.db<typeof schema>();
                const rows2 = await db2.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const row2 = rows2[0];
                if (row2) {
                  const payloadObj = JSON.parse(row2.payload) as Record<string, unknown>;
                  payloadObj.wkBars = fetched;
                  await db2
                    .update(schema.snapshots)
                    .set({ payload: JSON.stringify(payloadObj) })
                    .where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the bars */
              }
            }
          } catch {
            /* deep weekly fetch is a bonus; aggregated weekly carries the view */
          }
        }
      }
      // Weekly 200 EMA history extension: the 200-period weekly EMA
      // needs at least 200 weekly bars, but real deep weekly bars are
      // stored only for tickers with grade markers — every other name's
      // weekly view falls back to the ~52 weeks aggregated from daily
      // bars, far too short. When the effective weekly series has
      // fewer than 200 bars, fetch the same deep weekly history the
      // marker path uses (back to Jan 2021), use it for this response
      // when it is longer, and persist it as wkBars so later loads and
      // refreshes keep it. Names whose whole listed history is under
      // 200 weeks simply never reach 200 bars — their ema200 stays
      // null on every bar and no line is drawn.
      {
        const effectiveWeeklyLen = chartWkBars.length > weeklyPoints.length ? chartWkBars.length : weeklyPoints.length;
        if (effectiveWeeklyLen < 200) {
          try {
            const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
            let fetched: Bar[] = (wkFull.content.instrument?.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            if (fetched.length === 0) {
              // Fallback source for symbols the managed resolver misses.
              const y = await fetchYahoo(ticker, "1wk", "10y");
              if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
            }
            if (fetched.length > effectiveWeeklyLen) {
              chartWkBars = fetched;
              try {
                const db4 = ctx.db<typeof schema>();
                const rows4 = await db4.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const row4 = rows4[0];
                if (row4) {
                  const payloadObj = JSON.parse(row4.payload) as Record<string, unknown>;
                  payloadObj.wkBars = fetched;
                  await db4
                    .update(schema.snapshots)
                    .set({ payload: JSON.stringify(payloadObj) })
                    .where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the bars */
              }
            }
          } catch {
            /* deep weekly fetch is a bonus; aggregated weekly carries the view */
          }
        }
      }
      const weeklyChartPoints = dedupePeriodBars(repairPeriodTail(chartWkBars.length > weeklyPoints.length ? chartWkBars : weeklyPoints, points, mondayOf));
      const wcCloses = weeklyChartPoints.map((p) => p.close ?? 0);
      const wcE9 = emaSeries(wcCloses, 9);
      const wcE21 = emaSeries(wcCloses, 21);
      const wcE50 = emaSeries(wcCloses, 50);
      // EMA200 over the full weekly series: emaSeries seeds at bar 200,
      // so every value is null until 200 weekly bars exist — the line
      // appears only where the history honestly supports it.
      const wcE200 = emaSeries(wcCloses, 200);
      const weeklyBars = weeklyChartPoints.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: wcE9[i] ?? null,
        ema21: wcE21[i] ?? null,
        ema50: wcE50[i] ?? null,
        ema200: wcE200[i] ?? null,
      }));
      // Monthly CHART bars: real monthly OHLCV (provider interval "1mo",
      // back to Jan 2021 — probed 2026-11-08, 71 bars for MU). This is
      // the one chart where EVERY grade marker resolves to its own bar
      // by date: daily bars are capped at ~260 (from 2025-10-27), so a
      // marker like MU's daily-sleeve entry Buy (2025-10-15, 8 sessions
      // before the cap) has no daily bar at all. Display-only — monthly
      // EMAs are computed on the monthly series for display.
      //
      // Lazy backfill (same pattern as the weekly one): stored moBars
      // exist only after a marker-aware refresh or a previous detail
      // open, so fetch them on demand for ANY ticker whose snapshot
      // lacks them, use them for this response, and persist them into
      // the snapshot payload so later loads keep them.
      let monthlyChartPoints = raw.moBars;
      if (monthlyChartPoints.length === 0) {
        try {
          const moFull = await ctx.tool.finance_ticker(ticker, { interval: "1mo", since: "2021-01-01" });
          let fetched: Bar[] = (moFull.content.instrument?.history?.points ?? [])
            .filter((p) => p.date != null && p.close != null)
            .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          if (fetched.length === 0) {
            // Fallback source for symbols the managed resolver misses.
            const y = await fetchYahoo(ticker, "1mo", "10y");
            if (y) fetched = y.points.filter((p) => p.date >= "2021-01-01");
          }
          if (fetched.length > 0) {
            monthlyChartPoints = fetched;
            try {
              const db3 = ctx.db<typeof schema>();
              const rows3 = await db3.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
              const row3 = rows3[0];
              if (row3) {
                const payloadObj = JSON.parse(row3.payload) as Record<string, unknown>;
                payloadObj.moBars = fetched;
                await db3
                  .update(schema.snapshots)
                  .set({ payload: JSON.stringify(payloadObj) })
                  .where(eq(schema.snapshots.ticker, ticker));
              }
            } catch {
              /* persistence is best-effort; this response already has the bars */
            }
          }
        } catch {
          /* monthly is a bonus view; daily/weekly carry the detail page */
        }
      }
      monthlyChartPoints = dedupePeriodBars(repairPeriodTail(monthlyChartPoints, points, (d) => `${d.slice(0, 7)}-01`));
      const moCloses = monthlyChartPoints.map((p) => p.close ?? 0);
      const moE9 = emaSeries(moCloses, 9);
      const moE21 = emaSeries(moCloses, 21);
      const moE50 = emaSeries(moCloses, 50);
      const monthlyBars = monthlyChartPoints.map((p, i) => ({
        date: p.date,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
        volume: p.volume,
        ema9: moE9[i] ?? null,
        ema21: moE21[i] ?? null,
        ema50: moE50[i] ?? null,
        ema200: null,
      }));
      // Grade markers for this ticker, resolved BY DATE onto the chart
      // bars: barDate = the daily bar on the marker's own date (null
      // when the marker predates the stored daily window — the provider
      // caps daily history at ~260 bars, so 2022–Oct 2025 markers have
      // no daily bar); weekBarDate = the Monday of the weekly chart bar
      // containing the marker's date. The client positions each marker
      // at that bar's own close — the file's Adj Close price is never
      // used for placement.
      const gradeMarkers = resolveMarkerBars(mergedMarkers, points, weeklyChartPoints, monthlyChartPoints);

      // Sector read for the valuation section: peer medians computed
      // from every stored snapshot, with this name's (possibly just
      // backfilled) multiples substituted for its stored row.
      let allSnaps = (await loadSnapshots(ctx)).map((s) => (s.ticker === ticker ? snap : s));
      const valuationPeerGroup = peerGroupFor(ticker, buildPeerGroups(allSnaps));

      // EDGAR history series behind the numeric valuation's
      // own-history average (evHistAvg / evHistQuarters). Lazy
      // backfill — a snapshot stored before the series wiring
      // (or whose refresh missed EDGAR) carries no series, so fetch
      // the missing series for this name and, when fewer than 3
      // peers carry one, for the missing peers too, and persist
      // each into its stored payload (same pattern as the weekly /
      // monthly backfills above). One-time per name; failures leave
      // that leg honestly empty. (The series is no longer served as
      // a fair-value history payload — the chart overlay it fed was
      // removed 2026-11-14 and the payload with it, 2026-11-15;
      // the stored series stays because the history average is
      // computed from it at refresh.)
      {
        const groupTickers = PEER_GROUPS.find((g) => g.tickers.includes(ticker))?.tickers ?? [ticker];
        const byTicker = new Map(allSnaps.map((s) => [s.ticker, s]));
        const presentPeers = groupTickers.filter((t) => (byTicker.get(t)?.evHistSeries.length ?? 0) > 0).length;
        const targetMissing = (byTicker.get(ticker)?.evHistSeries.length ?? 0) === 0;
        const missing = groupTickers.filter(
          (t) => (byTicker.get(t)?.evHistSeries.length ?? 0) === 0 && !lazyHistMissed.has(t),
        );
        if (targetMissing || (presentPeers < 3 && missing.length > 0)) {
          const toFetch = missing;
          for (let i = 0; i < toFetch.length; i += 4) {
            const chunk = toFetch.slice(i, i + 4);
            const fetched = await Promise.all(
              chunk.map(async (t) => {
                try {
                  return { t, hist: await fetchEvHistSeries(t) };
                } catch {
                  return { t, hist: null };
                }
              }),
            );
            for (const { t, hist } of fetched) {
              if (!hist) {
                lazyHistMissed.add(t);
                continue;
              }
              const existing = byTicker.get(t);
              if (existing) {
                const updatedSnap = { ...existing, evHistSeries: hist.points, evHistAvg: hist.avg, evHistQuarters: hist.quarters };
                byTicker.set(t, updatedSnap);
                if (t === ticker) snap = updatedSnap;
              }
              try {
                const dbf = ctx.db<typeof schema>();
                const rowsF = await dbf.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, t));
                const rowF = rowsF[0];
                if (rowF) {
                  const payloadObj = JSON.parse(rowF.payload) as Record<string, unknown>;
                  payloadObj.evHistSeries = hist.points;
                  payloadObj.evHistAvg = hist.avg;
                  payloadObj.evHistQuarters = hist.quarters;
                  await dbf.update(schema.snapshots).set({ payload: JSON.stringify(payloadObj) }).where(eq(schema.snapshots.ticker, t));
                }
              } catch {
                /* persistence is best-effort; this response already has the series */
              }
            }
          }
          allSnaps = [...byTicker.values()];
        }
      }
      // Full-history extension: a series stored before the span-
      // pool reconstruction can start YEARS after the name's price
      // history (IREN: first point Sep 2025 against monthly bars
      // from Nov 2021). When the opened name's stored series starts
      // >185 days after its first monthly bar, refetch it once per
      // worker session and keep the refetch only if it reaches
      // earlier or resolves more points, persisted like the
      // backfill above. The scheduled full refresh rewrites every
      // name's series with the extended reconstruction regardless;
      // peers extend at their own open or that refresh.
      {
        const firstBarDate = monthlyChartPoints[0]?.date ?? weeklyBars[0]?.date ?? bars[0]?.date ?? null;
        const cur = allSnaps.find((s) => s.ticker === ticker);
        const firstPoint = cur?.evHistSeries?.[0]?.date ?? null;
        if (
          firstBarDate &&
          cur &&
          cur.evHistSeries.length > 0 &&
          firstPoint &&
          !lazyHistExtendTried.has(ticker) &&
          Date.parse(`${firstPoint}T00:00:00Z`) - Date.parse(`${firstBarDate}T00:00:00Z`) > 185 * 86400000
        ) {
          lazyHistExtendTried.add(ticker);
          try {
            const hist = await fetchEvHistSeries(ticker);
            if (hist && (hist.points.length > cur.evHistSeries.length || (hist.points[0] != null && hist.points[0].date < firstPoint))) {
              const updatedSnap = { ...cur, evHistSeries: hist.points, evHistAvg: hist.avg, evHistQuarters: hist.quarters };
              snap = updatedSnap;
              allSnaps = allSnaps.map((s) => (s.ticker === ticker ? updatedSnap : s));
              try {
                const dbf = ctx.db<typeof schema>();
                const rowsF = await dbf.select().from(schema.snapshots).where(eq(schema.snapshots.ticker, ticker));
                const rowF = rowsF[0];
                if (rowF) {
                  const payloadObj = JSON.parse(rowF.payload) as Record<string, unknown>;
                  payloadObj.evHistSeries = hist.points;
                  payloadObj.evHistAvg = hist.avg;
                  payloadObj.evHistQuarters = hist.quarters;
                  await dbf.update(schema.snapshots).set({ payload: JSON.stringify(payloadObj) }).where(eq(schema.snapshots.ticker, ticker));
                }
              } catch {
                /* persistence is best-effort; this response already has the series */
              }
            }
          } catch {
            /* keep the stored series */
          }
        }
      }
      // Live decision strip (held names only): the held set is the
      // ticker keys of current-holdings.json, read fresh on every
      // serve like the zones file — a name Ani stops holding loses
      // its strip the same day the file changes, and a name the
      // zones file does not carry never gets one.
      let decisionStrip: DecisionStrip | null = null;
      // IRE's share count for IREN's folded tag — read from the same
      // holdings file on this same serve; only IREN carries it.
      let ireShares: number | null = null;
      // Scenario simulation gate (2026-12-09 follow-up): computed
      // from THIS serve's live holdings read — Individual-account
      // share holdings only (kind "shares", >1 share, so AVAV's
      // single share and ASTS's short puts are out, and IRE — no
      // Individual shares — never qualifies). A sold name drops out
      // on the next serve after the file updates; a bought name
      // gains the paths from its snapshot beta + the displayed
      // price (see the re-anchor below). No beta → no simulation.
      let scenarioSim: ScenarioSim | null = null;
      let positionHeader: ReturnType<typeof buildPositionHeaders>[string] | null = null;
      try {
        const hres = await ctx.executePrivileged(privileged.readCurrentHoldings, {});
        if (hres.found && hres.content) {
          const swings = new Map(await Promise.all(
            [...parseHeldTickers(hres.content)].map(
              async (t) => [t, dailySwing((await loadRawPayload(ctx, t))?.points ?? [])] as [string, number | null],
            ),
          ));
          positionHeader =
            buildPositionHeaders(hres.content, new Map(allSnaps.map((x) => [x.ticker, x.price])), swings)[ticker] ?? null;
          if (ticker === "IREN") ireShares = parseHoldingsPositions(hres.content).shares.get("IRE") ?? null;
          if (parseHeldTickers(hres.content).has(ticker)) {
            decisionStrip = buildDecisionStrip(zonesTrendlines, snap);
            if (decisionStrip) {
              try {
                const ares = await ctx.executePrivileged(privileged.readDeltaAnalystState, {});
                if (ares.found && ares.content)
                  decisionStrip.analyst = parseAnalystStates(ares.content).get(ticker) ?? null;
              } catch { /* analyst state optional */ }
            }
          }
          const positions = parseHoldingsPositions(hres.content);
          const details = parsePositionDetails(hres.content);
          let call: ScenarioCallInfo | null = null;
          try {
            const sres = await ctx.executePrivileged(privileged.readScenarioLog, {});
            if (sres.found && sres.content) call = parseScenarioLog(sres.content);
          } catch {
            /* log unreadable → paths only, no tokens */
          }
          scenarioSim = buildScenarioSim({
            ticker,
            kind: details.get(ticker)?.kind ?? null,
            individualShares: positions.individual.get(ticker) ?? 0,
            beta: snap.beta,
            close: zonesTrendlines?.lastClose ?? snap.price,
            zonesAsOf: zonesTrendlines?.asOf ?? null,
            decisionStrip,
            snap,
            call,
            majorRows,
          });
        }
      } catch {
        /* holdings file unreadable → no strip, never a guessed one */
      }
      // Analyst breakdown for this name from the cached daily run:
      // the run's grade + veto cap, and one plain-language reason
      // sentence per analyst composed from the facts above (see
      // the analyst-reasons block). The tone layer's release file
      // is read on this serve — it supplies both the fundamental
      // leg's reported-quarter figures and the sentiment leg's
      // verbatim release summary, picked point-in-time at the
      // run's close date.
      const analystEntry = gradesSnap?.dailyGrades.find((g) => g.ticker === ticker) ?? null;
      let toneRec: ToneRecord | null = null;
      if (analystEntry) {
        try {
          const tres = await ctx.executePrivileged(privileged.readToneRelease, { ticker });
          if (tres.found && tres.content) toneRec = pickToneRecord(tres.content, gradesSnap?.latestClose ?? null);
        } catch {
          /* tone file unreadable → honest no-release wording */
        }
      }
      const analyst = buildAnalyst({ ticker, entry: analystEntry, snap, allSnaps, valuationPeerGroup, toneRec, toneStale: gradesSnap?.toneStale ?? false });
      return {
        found: true,
        snapshot: snap,
        bars,
        weeklyBars,
        monthlyBars,
        zonesTrendlines,
        decisionStrip,
        ireShares,
        nextCatalyst,
        levels,
        levelsSource,
        actionable,
        settings,
        liveGuard,
        liveDowngrade,
        earningsBlock,
        gradeMarkers,
        gradeTimeline: deriveGradeTimeline(
          historyEntries,
          isTracked ? DESK_BASELINE_DATE : undefined,
          deskDoc?.transitions?.[ticker] ?? [],
          deskGrade && (deskSince || deskDoc?.capturedAt)
            ? { grade: deskGrade, date: deskSince ?? deskDoc!.capturedAt!.slice(0, 10) }
            : null,
        ),
        gradeState,
        desk,
        valuationPeerGroup,
        chartLevels: buildChartLevels(levels),
        analyst,
        scenarioSim,
        positionHeader,
      };
    },
  }),

  getIntraday: defineAction({
    description: "Returns one ticker's intraday candles for the detail chart's 15-minute view: real 15-minute bars (Yahoo chart API, last ~5 trading days) with per-bar 9/21 EMAs computed on the intraday closes — 9 and 21 PERIODS OF THE INTRADAY BARS (≈2¼h / ≈5¼h of 15m bars), NOT the daily 9/21 EMAs — and a per-ET-session VWAP computed from the same window's real 1-minute bars (regular-session VWAP per Ani's standing definition: cumulative typical price × volume over the session's 1-minute bars; each served bar carries the VWAP at its own end, so the forming bar's point is the live VWAP and moves with every poll; the served bars' own typical-price computation survives only as the fallback for a bar the 1-minute fetch does not cover); when 15-minute bars cannot be fetched, falls back to the managed quote source's real 30-minute bars and says so in `note` (interval reports what was actually served — bars are never fabricated or resampled). Loaded lazily, only when the 15-minute view is opened for that ticker; the detail view polls it every few seconds during the regular session so the forming candle and the VWAP tail form live.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    response: z.object({
      available: z.boolean(),
      interval: z.enum(["15m", "30m"]).nullable(),
      note: z.string().nullable(),
      bars: z.array(
        z.object({
          ts: z.string(),
          open: z.number().nullable(),
          high: z.number().nullable(),
          low: z.number().nullable(),
          close: z.number().nullable(),
          volume: z.number().nullable(),
          ema9: z.number().nullable(),
          ema21: z.number().nullable(),
          vwap: z.number().nullable(),
        }),
      ),
    }),
    async handler(_ctx, args) {
      const ticker = args.ticker.toUpperCase();
      let raw: IntradayBar[] = [];
      let interval: "15m" | "30m" = "15m";
      let note: string | null = null;
      // The 1-minute series rides along on every serve: the session
      // VWAP below is computed from IT (Ani's standing definition —
      // regular-session VWAP from 1-minute bars, typical price,
      // volume-weighted), never from the served bars' own typical
      // prices. Both fetches are regular-session only (no pre/post
      // bars), so the VWAP is the regular session's by construction.
      const [raw15, raw1m] = await Promise.all([
        fetchYahooIntradayCached(ticker, "15m", "5d"),
        fetchYahooIntradayCached(ticker, "1m", "5d"),
      ]);
      raw = raw15;
      if (raw.length < 2) {
        // Fallback: the managed source's real 30-minute bars. Its
        // intraday points carry full ISO timestamps in `date`.
        try {
          const res = await _ctx.tool.finance_ticker(ticker, { interval: "30m" });
          const pts = (res.content.instrument?.history?.points ?? [])
            .filter((p) => p.date != null && p.close != null)
            .map((p) => ({ ts: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          if (pts.length >= 2) {
            raw = pts;
            interval = "30m";
            note = "15-minute bars weren't available — showing real 30-minute bars instead.";
          }
        } catch {
          /* both sources missed — honest unavailable below */
        }
      }
      if (raw.length < 2) return { available: false, interval: null, note: null, bars: [] };
      const closes = raw.map((b) => b.close ?? 0);
      const e9 = emaSeries(closes, 9);
      const e21 = emaSeries(closes, 21);
      // Cumulative VWAP points from the 1-minute bars: one point per
      // minute bar, per ET session (reset at each new ET date), the
      // value being the session VWAP through that minute. A served
      // bar's VWAP is the last 1-minute point before the served bar's
      // END — for the forming (last) bar that is the live VWAP right
      // now, so the line's tail redraws with every poll as the candle
      // forms.
      const minPts: { t: number; s: string; vwap: number }[] = [];
      {
        let cumPV = 0;
        let cumV = 0;
        let session = "";
        for (const b of raw1m) {
          const etDate = ET_DATE_FMT.format(new Date(b.ts));
          if (etDate !== session) {
            session = etDate;
            cumPV = 0;
            cumV = 0;
          }
          if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
            cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
            cumV += b.volume;
          }
          if (cumV > 0) minPts.push({ t: Date.parse(b.ts), s: etDate, vwap: cumPV / cumV });
        }
      }
      const barMs = (interval === "30m" ? 30 : 15) * 60_000;
      let mi = 0;
      // Session VWAP from the served bars themselves — kept ONLY as
      // the fallback for a served bar the 1-minute series does not
      // cover (a fetch gap); wherever 1-minute bars exist they win.
      let cumPV = 0;
      let cumV = 0;
      let session = "";
      const bars = raw.map((b, i) => {
        const etDate = ET_DATE_FMT.format(new Date(b.ts));
        if (etDate !== session) {
          session = etDate;
          cumPV = 0;
          cumV = 0;
        }
        let legacy: number | null = cumV > 0 ? cumPV / cumV : null;
        if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
          cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
          cumV += b.volume;
          legacy = cumPV / cumV;
        }
        const end = Date.parse(b.ts) + barMs;
        while (mi < minPts.length && minPts[mi]!.t < end) mi++;
        // Same-session points only: the last minute point before the
        // bar's end must belong to the bar's own session, never the
        // previous session's tail.
        const lastMin = mi > 0 ? minPts[mi - 1]! : null;
        const fromMinutes = lastMin && lastMin.s === etDate ? lastMin.vwap : null;
        return { ...b, ema9: e9[i] ?? null, ema21: e21[i] ?? null, vwap: fromMinutes ?? legacy };
      });
      return { available: true, interval, note, bars };
    },
  }),

  getLiveSession: defineAction({
    description: "Returns one ticker's live regular-session tail for the open detail view, aggregated fresh from the session's real 1-minute bars (Yahoo chart API, regular session only): the latest trade price, the regular-session VWAP (cumulative typical price × volume over the 1-minute bars — Ani's standing VWAP definition), and today's forming daily bar (open = the session's first minute open, high/low the session extremes so far, close = the latest trade, volume the session total). The detail view polls this every few seconds while the regular session is live so the daily chart's in-progress candle, the header price and the live price line form live; available is false when no 1-minute bar exists yet (pre-open, or the fetch missed) and the client then keeps its stored-snapshot values.",
    request: z.object({ ticker: z.string().min(1).max(10) }),
    response: z.object({
      available: z.boolean(),
      price: z.number().nullable(),
      vwap: z.number().nullable(),
      bar: z
        .object({
          date: z.string(),
          open: z.number(),
          high: z.number(),
          low: z.number(),
          close: z.number(),
          volume: z.number().nullable(),
        })
        .nullable(),
      asOf: z.string().nullable(),
    }),
    async handler(_ctx, args) {
      const ticker = args.ticker.toUpperCase();
      const raw = await fetchYahooIntradayCached(ticker, "1m", "1d");
      const last = raw[raw.length - 1];
      if (!last || last.close == null) return { available: false, price: null, vwap: null, bar: null, asOf: null };
      // Only the LAST ET session present in the series is the live
      // one (a range=1d fetch can tail into the previous session);
      // everything before it is a completed session, not the forming
      // bar.
      const sessionDate = ET_DATE_FMT.format(new Date(last.ts));
      const bars = raw.filter((b) => ET_DATE_FMT.format(new Date(b.ts)) === sessionDate);
      let open: number | null = null;
      let high = -Infinity;
      let low = Infinity;
      let volume: number | null = null;
      let cumPV = 0;
      let cumV = 0;
      for (const b of bars) {
        if (open == null) open = b.open ?? b.close;
        if (b.high != null) high = Math.max(high, b.high);
        if (b.low != null) low = Math.min(low, b.low);
        if (b.volume != null) volume = (volume ?? 0) + b.volume;
        if (b.volume != null && b.volume > 0 && b.high != null && b.low != null && b.close != null) {
          cumPV += ((b.high + b.low + b.close) / 3) * b.volume;
          cumV += b.volume;
        }
      }
      const close = last.close;
      if (open == null || close == null || !Number.isFinite(high) || !Number.isFinite(low)) {
        return { available: false, price: null, vwap: null, bar: null, asOf: null };
      }
      // Monotonic forming bar: Yahoo restates the in-progress
      // minute between fetches, so a fresh aggregate can tick DOWN
      // in volume (or narrow the extremes) versus the previous
      // serve — a cumulative session bar cannot un-trade. Merge
      // against the last aggregate served for this ticker + session:
      // the open is the first-seen open, the extremes only widen,
      // the volume only grows; close / price / VWAP stay the fresh
      // read.
      const prevAgg = liveSessionAgg.get(ticker);
      let bar = { date: sessionDate, open, high, low, close, volume };
      if (prevAgg && prevAgg.date === sessionDate) {
        bar = {
          date: sessionDate,
          open: prevAgg.open,
          high: Math.max(high, prevAgg.high),
          low: Math.min(low, prevAgg.low),
          close,
          volume: volume != null && prevAgg.volume != null ? Math.max(volume, prevAgg.volume) : (volume ?? prevAgg.volume),
        };
      }
      liveSessionAgg.set(ticker, bar);
      return {
        available: true,
        price: close,
        vwap: cumV > 0 ? cumPV / cumV : null,
        bar,
        asOf: last.ts,
      };
    },
  }),

  updateSettings: defineAction({
    description: "Saves the user's position size, entry price and chart levels for one ticker (their own records, edited in the UI), plus the optional Today-panel position note and its show-through date (YYYY-MM-DD). Levels, note and note-until are all optional: any of them omitted keeps its stored value, so a position-only save (shares / entry price / note) never wipes the user's chart levels.",
    request: z.object({
      ticker: z.string().min(1).max(10),
      shares: z.number().nullable(),
      entryPrice: z.number().nullable(),
      levels: z.array(levelSchema).max(12).optional(),
      note: z.string().max(300).nullable().optional(),
      noteUntil: z
        .string()
        .regex(/^\d{4}-\d{2}-\d{2}$/)
        .nullable()
        .optional(),
    }),
    response: z.object({ ok: z.literal(true) }),
    async handler(ctx, args): Promise<{ ok: true }> {
      const db = ctx.db<typeof schema>();
      const ticker = args.ticker.toUpperCase();
      // Optional fields keep their stored values when omitted — a
      // caller saving only the position must not blank the levels or
      // the note the user already has on file.
      let levels: z.infer<typeof levelSchema>[] | null = args.levels ?? null;
      let note: string | null = args.note !== undefined ? args.note : null;
      let noteUntil: string | null = args.noteUntil !== undefined ? args.noteUntil : null;
      if (levels == null || args.note === undefined || args.noteUntil === undefined) {
        const rows = await db.select().from(schema.tickerSettings).where(eq(schema.tickerSettings.ticker, ticker));
        const existing = rows[0];
        if (existing) {
          if (levels == null) {
            try {
              levels = z.array(levelSchema).parse(JSON.parse(existing.levels));
            } catch {
              levels = [];
            }
          }
          if (args.note === undefined) note = existing.note ?? null;
          if (args.noteUntil === undefined) noteUntil = existing.noteUntil ?? null;
        }
      }
      const finalLevels = levels ?? [];
      await db
        .insert(schema.tickerSettings)
        .values({ ticker, shares: args.shares, entryPrice: args.entryPrice, levels: JSON.stringify(finalLevels), note, noteUntil })
        .onConflictDoUpdate({
          target: schema.tickerSettings.ticker,
          set: { shares: args.shares, entryPrice: args.entryPrice, levels: JSON.stringify(finalLevels), note, noteUntil },
        });
      ctx.invalidateQueries();
      return { ok: true };
    },
  }),

  refreshDashboard: defineAction({
    description: "Fetches live quotes and daily history for the full watchlist (ctx.tool.finance_ticker primary, Yahoo Finance chart-API fallback for symbols its resolver misses), recomputes all technicals and levels inputs, fetches valuation multiples for every name (trailing / forward P/E, PEG, P/S, EV/Sales, EV/EBITDA, profit margin, revenue growth — Yahoo Finance quote + quoteSummary via its cookie/crumb flow, merged per-field over the stored values so a source miss never blanks a multiple), plus the forward-sales read: next-twelve-months consensus revenue per name (Yahoo earningsTrend quarterly + fiscal-year revenue estimates anchored on reported quarters; null when no reliable consensus closes) behind EV / fwd sales (the board's one comparison metric — enterprise value, so debt counts) and the minor forward P/S — all of it behind a permanent validation gate: Yahoo's enterprise value must sit within 0.4–4.0× market cap or be rebuilt from its debt/cash lines and re-gated (ASML's Yahoo EV reads $31.85T and is rebuilt; a name whose EV cannot be validated shows n/a for every EV multiple), non-USD statement figures (ASML EUR, TSM TWD) are FX-converted to USD before any multiple is computed, the NTM revenue anchor must sit within 0.5–8.0× reported TTM revenue, and a computed EV / fwd sales outside 0.25–60× is quarantined to n/a with its anchor; quarantines are logged in the refresh log, and each name's own historical average EV/S over the last 12 reported quarters (SEC EDGAR filing revenue, shares, debt and cash with Yahoo monthly closes; null when no usable series exists), refreshes sourced catalysts and earnings dates, saves fresh snapshots, and re-reads the completed grades snapshot, grade markers and per-name grade-action history from the paper trade's grades.json / grade_markers_daily.json / grade_actions_uniform.json (uniform current-formula backfill, reset cadence), plus the live strategy track state from the challenger track's status.json / ledger.csv, the #33 parallel track state from the hybrid33 track's status.json / ledger.csv, the H3 benchmark ledger.csv, the C5-V3 forward track state from the c5v3 track's status.json / ledger.csv, and the Desk tracker snapshot (latest.json + snapshots.jsonl + baseline from the deepmatter-tracking folder). Each snapshot also carries the extended-hours line for the session in progress at refresh time (pre-market at the 8am run, overnight at the evening run): the latest extended-session trade next to the regular close, display context only, from Yahoo Finance v7 quote pre/post-market fields (CNBC's quote API as fallback) for pre-market / after-hours, and from the overnight price writer's file (hidden_files/overnight-prices.json) for the overnight session. Runs on the 8am/8pm ET weekday schedule and from the Refresh button.",
    request: z.object({}),
    response: z.object({ ok: z.boolean(), updated: z.number(), failed: z.array(z.string()), refreshedAt: z.string() }),
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates, privileged.readOvernightPrices],
    async handler(ctx) {
      await ensureSeeds(ctx);
      await syncEarningsDates(ctx, true);
      const db = ctx.db<typeof schema>();
      const failed: string[] = [];
      let updated = 0;
      const now = new Date();

      // Grade markers are synced FIRST: the set of tickers that carry
      // markers decides which tickers also store real weekly bars (the
      // only history deep enough to render the earliest grade markers).
      // The per-name grade-action history is re-read alongside (it
      // feeds the charts' grade-transition markers on detail open).
      await syncGradeMarkers(ctx);
      await syncGradeActionsHistory(ctx);
      const markerDoc = await loadGradeMarkers(ctx);
      const markerTickers = new Set(Object.keys(markerDoc?.markersByTicker ?? {}));

      // Previously stored beta / market cap / valuation multiples per
      // ticker — carried forward when the fallback quote source (which
      // carries none of them) serves a ticker, or when the valuation
      // source misses a name, so a partial refresh never blanks them.
      const priorStats = new Map<string, { beta: number | null; marketCap: number | null } & ValuationData & { valuationAsOf: string | null }>();
      for (const row of await db.select().from(schema.snapshots)) {
        try {
          const p = JSON.parse(row.payload) as { beta?: number | null; marketCap?: number | null; valuationAsOf?: string | null } & Partial<ValuationData>;
          priorStats.set(row.ticker, {
            beta: p.beta ?? null,
            marketCap: p.marketCap ?? null,
            peTrailing: p.peTrailing ?? null,
            peForward: p.peForward ?? null,
            peg: p.peg ?? null,
            priceSales: p.priceSales ?? null,
            evSales: p.evSales ?? null,
            evEbitda: p.evEbitda ?? null,
            priceBook: p.priceBook ?? null,
            profitMargin: p.profitMargin ?? null,
            revenueGrowth: p.revenueGrowth ?? null,
            valuationBasePrice: p.valuationBasePrice ?? null,
            sharesOutstanding: p.sharesOutstanding ?? null,
            netDebt: p.netDebt ?? null,
            totalRevenue: p.totalRevenue ?? null,
            ebitda: p.ebitda ?? null,
            epsTtm: p.epsTtm ?? null,
            epsForward: p.epsForward ?? null,
            evSalesForward: p.evSalesForward ?? null,
            priceSalesForward: p.priceSalesForward ?? null,
            revenueForward: p.revenueForward ?? null,
            evHistAvg: p.evHistAvg ?? null,
            evHistQuarters: p.evHistQuarters ?? null,
            evHistSeries: Array.isArray(p.evHistSeries) ? p.evHistSeries : [],
            valuationAsOf: p.valuationAsOf ?? null,
          });
        } catch {
          /* unparsable stored payload — nothing to carry forward */
        }
      }

      // Valuation multiples for the whole watchlist (Yahoo crumb flow:
      // one batch quote + one quoteSummary per name). A total miss
      // leaves the map empty and every name keeps its stored multiples
      // via the carry-forward above. Every multiple passes the
      // validation gate first (see the gate note above
      // ntmRevenueFromTrend); quarantines land in the refresh log.
      const valuationQuarantines: string[] = [];
      const valMap = await fetchYahooValuations(ALL_TICKERS, valuationQuarantines);

      // Extended-hours line for the session in progress at this
      // refresh (the 8am refresh lands in pre-market, the evening
      // one in the overnight session): the source batches (Yahoo
      // pre/post fields, CNBC extended quotes) fetched once and
      // shared by every ticker; in the overnight session the
      // writer's file is read instead (its only source). See the
      // extended-hours block above fetchYahooExtended.
      const extSession = extSessionOf(now);
      const extLive = extSession === "pre" || extSession === "post";
      const extYahoo = extLive ? await fetchYahooExtended(ALL_TICKERS) : new Map<string, YahooExt>();
      const extCnbc = extLive ? await fetchCnbcExtended(ALL_TICKERS) : new Map<string, CnbcExt>();
      const extFile = extSession === "overnight" ? await loadOvernightFileQuotes(ctx, now) : new Map<string, OvernightFileQuote>();

      const fetchOne = async (ticker: string): Promise<void> => {
        try {
          // `since` widens the daily window from the 64-bar default to the
          // provider's ~260-bar cap (about a year of trading days) so the
          // chart and backtest can be verified well beyond one month.
          // When the managed resolver misses the symbol entirely (the
          // 2026-11-09 QQQ/MU/SPY/… outage), the Yahoo chart-API
          // fallback supplies the same quote + history shape; its
          // daily series is trimmed to the same ~260-bar window.
          type InstShape = {
            name: string;
            price: number;
            change: number | null;
            change_percent: number | null;
            high: number | null;
            low: number | null;
            week_52_high: number | null;
            week_52_low: number | null;
            beta: number | null;
            market_cap: number | null;
            as_of: string | null;
          };
          let inst: InstShape | null = null;
          let points: Bar[] = [];
          const res = await ctx.tool.finance_ticker(ticker, { interval: "1d", since: "2024-01-01" });
          const primary = res.content.instrument;
          // Trailing P/E fallback: the managed instrument's summary
          // text carries "Price/earnings (trailing 12 months): X" —
          // used only when the Yahoo valuation fetch missed this
          // name's trailing P/E entirely.
          let summaryPe: number | null = null;
          const summaryText = (primary as unknown as { summary?: unknown } | null)?.summary;
          if (typeof summaryText === "string") {
            const peMatch = summaryText.match(/Price\/earnings \(trailing 12 months\):\s*([\d.]+)/);
            if (peMatch) {
              const v = Number(peMatch[1]);
              if (Number.isFinite(v) && v > 0) summaryPe = Math.round(v * 100) / 100;
            }
          }
          let wrongInstrument = false;
          // Yahoo chart quote for this symbol (USD, symbol-exact) —
          // the identity anchor below, and the verified USD source
          // the market-cap / 52-week repair further down reads from.
          let anchorQuote: QuoteData | null = null;
          if (primary && primary.price != null) {
            if (primaryLooksWrong(primary.name)) {
              wrongInstrument = true;
            } else {
              anchorQuote = await fetchYahoo(ticker, "1d", "5d");
              if (anchorQuote && anchorQuote.price > 0 && Math.abs(primary.price - anchorQuote.price) / anchorQuote.price > 0.15)
                wrongInstrument = true;
            }
          }
          if (primary && primary.price != null && !wrongInstrument) {
            inst = {
              name: primary.name,
              price: primary.price,
              change: primary.change ?? null,
              change_percent: primary.change_percent ?? null,
              high: primary.high ?? null,
              low: primary.low ?? null,
              week_52_high: primary.week_52_high ?? null,
              week_52_low: primary.week_52_low ?? null,
              beta: primary.beta ?? null,
              market_cap: primary.market_cap ?? null,
              as_of: primary.as_of ?? null,
            };
            points = (primary.history?.points ?? [])
              .filter((p) => p.date != null && p.close != null)
              .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
          } else {
            const y = await fetchYahoo(ticker, "1d", "2y");
            if (y) {
              anchorQuote = y;
              inst = {
                name: y.name ?? ticker,
                price: y.price,
                change: y.change,
                change_percent: y.changePercent,
                high: y.high,
                low: y.low,
                week_52_high: y.week52High,
                week_52_low: y.week52Low,
                beta: priorStats.get(ticker)?.beta ?? null,
                market_cap: priorStats.get(ticker)?.marketCap ?? null,
                as_of: y.asOf,
              };
              points = y.points.slice(-260);
            }
          }
          // Stale-history repair (2026-12-06, verified live in the
          // sandbox): the managed provider's instrument PRICE is
          // current while its history can end a full session behind
          // (IREN: price = the Dec 4 close $14.48 while its history
          // stopped at Dec 3, close $16.30) — left alone, the chart's
          // last candle, its close marker and every bar-derived
          // technical trail the market by a session, permanently.
          // The Yahoo anchor quote fetched above carries the true
          // latest session; when it is newer than the provider's last
          // history point, the full Yahoo series replaces the points
          // (in the same verification diff, Yahoo's closes matched
          // the provider's on all 258 overlapping dates).
          if (inst && anchorQuote && points.length > 0) {
            const lastPoint = points[points.length - 1]!.date;
            const anchorLast = anchorQuote.points[anchorQuote.points.length - 1]?.date ?? null;
            if (anchorLast && anchorLast > lastPoint) {
              const y = await fetchYahoo(ticker, "1d", "2y");
              if (y && y.points.length > 0 && y.points[y.points.length - 1]!.date > lastPoint) points = y.points.slice(-260);
            }
          }
          if (!inst) {
            failed.push(ticker);
            return;
          }
          // One regular-price resolution for both surfaces
          // (2026-12-16 CLS parity failure): outside the regular
          // session the price is the last completed bar close, so a
          // lagging zones file / drifting provider print can never
          // revert a name to a stale close on either surface.
          const price =
            resolveRegularPrice({ points, quotePrice: inst.price, now }).price ?? inst.price;
          let wkPoints: { date: string; close: number }[] = [];
          if (ticker === "IREN" || ticker === "QQQ") {
            try {
              const wk = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2023-01-01" });
              wkPoints = (wk.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, close: p.close! }));
            } catch {
              /* weekly is a bonus; daily carries the board */
            }
            if (wkPoints.length === 0) {
              // Fallback source (QQQ's resolver miss would otherwise
              // starve the 3-year regime gate of its weekly series).
              const y = await fetchYahoo(ticker, "1wk", "10y");
              if (y) {
                wkPoints = y.points.filter((p) => p.date >= "2023-01-01" && p.close != null).map((p) => ({ date: p.date, close: p.close! }));
              }
            }
          }
          // Real weekly OHLCV bars for tickers with grade markers: 260
          // weeks back to Nov 2021. The provider caps DAILY history at
          // the most recent ~260 bars (earliest daily bar obtainable is
          // 2025-10-27), so daily bars can never reach the 2022–2025
          // grade markers — the weekly series is what renders them.
          // Display-only; nothing else reads these bars.
          let wkBars: Bar[] = [];
          if (markerTickers.has(ticker)) {
            try {
              const wkFull = await ctx.tool.finance_ticker(ticker, { interval: "1w", since: "2021-01-01" });
              wkBars = (wkFull.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            } catch {
              /* weekly extension is a bonus; aggregated weekly carries the view */
            }
            if (wkBars.length === 0) {
              const y = await fetchYahoo(ticker, "1wk", "10y");
              if (y) wkBars = y.points.filter((p) => p.date >= "2021-01-01");
            }
          }
          // Real monthly OHLCV bars for the same marker tickers (back
          // to Jan 2021): the Monthly chart is where every grade marker
          // — including entries that predate the ~260-bar daily cap,
          // like MU's 2025-10-14 Buy — resolves to its own bar by date.
          // Display-only, like wkBars. Other tickers backfill monthly
          // bars lazily on their first detail open.
          let moBars: Bar[] = [];
          if (markerTickers.has(ticker)) {
            try {
              const moFull = await ctx.tool.finance_ticker(ticker, { interval: "1mo", since: "2021-01-01" });
              moBars = (moFull.content.instrument?.history?.points ?? [])
                .filter((p) => p.date != null && p.close != null)
                .map((p) => ({ date: p.date!, open: p.open ?? null, high: p.high ?? null, low: p.low ?? null, close: p.close, volume: p.volume ?? null }));
            } catch {
              /* monthly extension is a bonus; detail view backfills lazily */
            }
            if (moBars.length === 0) {
              const y = await fetchYahoo(ticker, "1mo", "10y");
              if (y) moBars = y.points.filter((p) => p.date >= "2021-01-01");
            }
          }
          const tech = buildTechnicals(ticker, points, price, wkPoints);

          // Fetch-time repair of the primary record's home-market
          // fields (2026-11-14 audit of all 56 tickers). The managed
          // provider prices TSM's USD ADR but returns its Taiwan
          // listing's figures for market cap and the 52-week range:
          // cap stored as ~$62.1 TRILLION (the TWD figure) and a
          // per-share TWD range of 1375–2590 against a $398.73
          // price. CLS's record is corrupt the same way: price
          // $240.34 under a stated $276.06 low, and a cap implying
          // ~181M shares against the verified 126M — which is why
          // its stored EV / fwd sales (0.8×, computed on Yahoo's
          // USD cap) never reconciled with the displayed cap
          // (1.19× recomputed from it). A 52-week range the price
          // sits more than 5% outside of cannot be the listed
          // instrument's USD range — stale-range lag on a big day
          // is a few percent at most (the same session NVDA sat 1%
          // under its low and four names sat ≤1.5% over their
          // highs) — so when the range is impossible, the record's
          // cap and range are repaired from the verified USD
          // sources already fetched: Yahoo's chart range (the
          // identity anchor — TSM $266.82–$487.47, CLS
          // $197.50–$474.03, both bracketing the price) and shares
          // outstanding × price (Yahoo's own quote cap for both
          // names, to the dollar: TSM $2.068T, CLS $30.31B — the
          // cap every live recompute on this board already uses).
          // A field with no verified replacement is quarantined to
          // n/a rather than displayed impossible. TSM's statement
          // figures (TTM revenue, NTM revenue) are NOT affected:
          // fetchYahooValuations already converts them from TWD at
          // the Nov 13 gate's FX rate — cap and range were the two
          // fields still arriving unconverted.
          let marketCap = inst.market_cap ?? null;
          let week52High = inst.week_52_high ?? null;
          let week52Low = inst.week_52_low ?? null;
          const rangeImpossible =
            (week52Low != null && price < week52Low * 0.95) || (week52High != null && price > week52High * 1.05);
          if (rangeImpossible) {
            const yHi = anchorQuote?.week52High ?? null;
            const yLo = anchorQuote?.week52Low ?? null;
            const yahooRangeOk = yHi != null && yLo != null && price >= yLo && price <= yHi;
            week52High = yahooRangeOk ? yHi : null;
            week52Low = yahooRangeOk ? yLo : null;
            const shares = valMap.get(ticker)?.sharesOutstanding ?? priorStats.get(ticker)?.sharesOutstanding ?? null;
            marketCap = shares != null ? Math.round(shares * price) : null;
            const msg = `${ticker}: primary market cap / 52-week range inconsistent with its USD price — repaired from Yahoo USD quote fields`;
            if (!valuationQuarantines.includes(msg)) valuationQuarantines.push(msg);
            console.warn(`[valuation-gate] repaired ${msg}`);
          }
          // One cap basis (2026-12-29): when the fresh Yahoo
          // valuation fetch carries a share count, the stored cap
          // is that count × price — the same basis every multiple
          // uses. The primary provider's cap can lag a real
          // issuance (IREN: $5.83B implying ~412.9M shares vs the
          // validated 424.36M count, $5.99B); storing it beside
          // Yahoo-basis multiples made the row disagree with
          // itself. No fresh count → provider cap stands.
          marketCap = reconciledMarketCap(valMap.get(ticker)?.sharesOutstanding ?? null, price, marketCap);

          // Extended-hours line for the session in progress,
          // measured against this name's regular price (display
          // only — nothing below reads it).
          const ext = resolveExtQuote(price, extYahoo.get(ticker), extCnbc.get(ticker), extFile.get(ticker), extSession, now);
          // Day change / prev close from the daily series only (see
          // dailySeriesBases): the provider's own change — and any
          // prevClose derived from it — is never the base. The
          // provider values survive only as the fallback for a
          // series too short to compute from.
          const bases = dailySeriesBases(points, price, now);
          const dayChange = bases ? Math.round((price - bases.changeBase) * 10000) / 10000 : (inst.change ?? null);
          const dayChangePercent = bases ? ((price - bases.changeBase) / bases.changeBase) * 100 : (inst.change_percent ?? null);
          const dayPrevClose = bases
            ? Math.round((ext ? bases.lastCompletedClose : bases.changeBase) * 100) / 100
            : inst.change != null
              ? Math.round((price - inst.change) * 100) / 100
              : null;
          const snap: Snapshot & { points: Bar[]; wkPoints: { date: string; close: number }[]; wkBars: Bar[]; moBars: Bar[] } = {
            ticker,
            name: inst.name,
            tier: TIER_OF.get(ticker) ?? 3,
            price,
            change: dayChange,
            changePercent: dayChangePercent,
            prevClose: dayPrevClose,
            dayHigh: inst.high ?? null,
            dayLow: inst.low ?? null,
            extPrice: ext?.price ?? null,
            extChangePercent: ext?.changePercent ?? null,
            extSession: ext?.session ?? null,
            extAsOf: ext?.asOf ?? null,
            beta: inst.beta ?? null,
            marketCap,
            week52High,
            week52Low,
            ema9: tech.ema9, ema21: tech.ema21, ema50: tech.ema50, ema9w: tech.ema9w, ema21w: tech.ema21w,
            bbUpper: tech.bbUpper, bbMid: tech.bbMid, bbLower: tech.bbLower,
            atr14: tech.atr14, rsi14: tech.rsi14, sma200: tech.sma200, ret12m: tech.ret12m,
            adx14: tech.adx14, realisedVol: tech.realisedVol,
            // Valuation multiples: fresh Yahoo values win per field;
            // a field the source missed keeps the stored value, and
            // the trailing P/E falls back to the managed summary's
            // stated figure before going null.
            peTrailing: valMap.get(ticker)?.peTrailing ?? priorStats.get(ticker)?.peTrailing ?? summaryPe,
            peForward: valMap.get(ticker)?.peForward ?? priorStats.get(ticker)?.peForward ?? null,
            peg: valMap.get(ticker)?.peg ?? priorStats.get(ticker)?.peg ?? null,
            priceSales: valMap.get(ticker)?.priceSales ?? priorStats.get(ticker)?.priceSales ?? null,
            evSales: valMap.get(ticker)?.evSales ?? priorStats.get(ticker)?.evSales ?? null,
            evEbitda: valMap.get(ticker)?.evEbitda ?? priorStats.get(ticker)?.evEbitda ?? null,
            priceBook: valMap.get(ticker)?.priceBook ?? priorStats.get(ticker)?.priceBook ?? null,
            profitMargin: valMap.get(ticker)?.profitMargin ?? priorStats.get(ticker)?.profitMargin ?? null,
            revenueGrowth: valMap.get(ticker)?.revenueGrowth ?? priorStats.get(ticker)?.revenueGrowth ?? null,
            valuationAsOf: valMap.has(ticker) ? now.toISOString() : (priorStats.get(ticker)?.valuationAsOf ?? null),
            // Fundamentals anchor for the live recompute: fresh
            // values win per field; a missed field keeps the stored
            // fundamental so the live basis never degrades. When the
            // fresh set carries no anchor price (quote missed), the
            // stored multiples and the stored anchor belong to the
            // same older fetch and stay paired.
            valuationBasePrice: valMap.get(ticker)?.valuationBasePrice ?? (valMap.has(ticker) ? price : (priorStats.get(ticker)?.valuationBasePrice ?? null)),
            sharesOutstanding: valMap.get(ticker)?.sharesOutstanding ?? priorStats.get(ticker)?.sharesOutstanding ?? null,
            netDebt: valMap.get(ticker)?.netDebt ?? priorStats.get(ticker)?.netDebt ?? null,
            totalRevenue: valMap.get(ticker)?.totalRevenue ?? priorStats.get(ticker)?.totalRevenue ?? null,
            ebitda: valMap.get(ticker)?.ebitda ?? priorStats.get(ticker)?.ebitda ?? null,
            epsTtm: valMap.get(ticker)?.epsTtm ?? priorStats.get(ticker)?.epsTtm ?? null,
            epsForward: valMap.get(ticker)?.epsForward ?? priorStats.get(ticker)?.epsForward ?? null,
            evSalesForward: valMap.get(ticker)?.evSalesForward ?? priorStats.get(ticker)?.evSalesForward ?? null,
            priceSalesForward: valMap.get(ticker)?.priceSalesForward ?? priorStats.get(ticker)?.priceSalesForward ?? null,
            revenueForward: valMap.get(ticker)?.revenueForward ?? priorStats.get(ticker)?.revenueForward ?? null,
            evHistAvg: valMap.get(ticker)?.evHistAvg ?? priorStats.get(ticker)?.evHistAvg ?? null,
            evHistQuarters: valMap.get(ticker)?.evHistQuarters ?? priorStats.get(ticker)?.evHistQuarters ?? null,
            evHistSeries: valMap.get(ticker)?.evHistSeries ?? priorStats.get(ticker)?.evHistSeries ?? [],
            valuationLiveAt: now.toISOString(),
            ret3y: tech.ret3y, ret5d: tech.ret5d, ret1m: tech.ret1m, dist9: tech.dist9, dist21: tech.dist21,
            volRatio: tech.volRatio, candle: tech.candle, swingHigh20: tech.swingHigh20, swingLow20: tech.swingLow20,
            score: tech.score, bullSignals: tech.bullSignals, closes: tech.closes,
            asOf: inst.as_of ?? now.toISOString(),
            points,
            wkPoints,
            wkBars,
            moBars,
          };
          await db
            .insert(schema.snapshots)
            .values({ ticker, payload: JSON.stringify(snap), asOf: now })
            .onConflictDoUpdate({ target: schema.snapshots.ticker, set: { payload: JSON.stringify(snap), asOf: now } });
          updated++;
        } catch {
          failed.push(ticker);
        }
      };

      // Batched parallel fetch — one call per ticker, chunks of 8.
      for (let i = 0; i < ALL_TICKERS.length; i += 8) {
        await Promise.all(ALL_TICKERS.slice(i, i + 8).map(fetchOne));
      }

      // Catalysts — sourced headlines, replaced wholesale. The search
      // windows are built from TODAY's month on every run: these
      // queries used to carry frozen November 2026 dates, so every
      // refresh re-fetched the same mid-November headlines and the
      // board's "Latest reporting" could never advance past Nov 17
      // (found 2026-11-26 — the recurring staleness behind "did you
      // fix everything from last night?"). Dated results older than
      // 21 days are dropped for the same reason: the panel is the
      // latest reporting or it is nothing.
      try {
        const monthYear = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "long", year: "numeric" }).format(new Date());
        const queries: { topic: string; q: string }[] = [
          { topic: "Earnings watch", q: `CoreWeave CRWV IREN Nebius earnings news ${monthYear}` },
          { topic: "Market catalysts", q: `stock market catalysts this week Fed CPI jobs earnings ${monthYear}` },
          { topic: "Fed / FOMC", q: `FOMC Federal Reserve rate decision outlook ${monthYear}` },
          { topic: "AI / neocloud", q: `IREN CoreWeave Nebius Applied Digital data center news ${monthYear}` },
        ];
        const rows: { topic: string; title: string; source: string | null; url: string | null; publishedAt: string | null }[] = [];
        const seen = new Set<string>();
        for (const { topic, q } of queries) {
          const res = await ctx.tool.web_search(q);
          let added = 0;
          for (const r of res.content.results) {
            if (added >= 4) break;
            if (!r.url || seen.has(r.url)) continue;
            const publishedAt = r.published_at ?? null;
            if (publishedAt) {
              const t = Date.parse(publishedAt);
              if (Number.isFinite(t) && Date.now() - t > 21 * 86400000) continue;
            }
            seen.add(r.url);
            rows.push({ topic, title: r.title, source: r.source ?? null, url: r.url, publishedAt });
            added++;
          }
        }
        if (rows.length) {
          await db.delete(schema.catalysts);
          await db.insert(schema.catalysts).values(rows.map((r) => ({ topic: r.topic, title: r.title, source: r.source, url: r.url, publishedAt: r.publishedAt })));
        }
      } catch {
        /* keep prior catalysts on search failure */
      }


      // Grades snapshot — regenerated by the paper trade's grading job at
      // ~07:39 / ~19:39 ET, just before this refresh runs. Read it fresh
      // every time; a missing or malformed file keeps the stored copy.
      await syncGradesSnapshot(ctx);

      // Live strategy track — the challenger track (now running #72)
      // updates weekdays ~16:05 ET; the 8pm refresh picks up that
      // day's state and the 8am refresh re-reads the same files. The
      // H3 ledger rides along for the benchmark line. Failures keep
      // the stored state.
      await syncStrategyTrack(ctx);

      // #33 parallel track — same pattern: its own job updates
      // status.json / ledger.csv in hybrid33-paper-trading/; failures
      // keep the stored state.
      await syncHybrid33Track(ctx);

      // C5-V3 forward track (completed grades) — same pattern: its own
      // job updates status.json / ledger.csv; failures keep the stored
      // state.
      await syncC5v3Track(ctx);

      // DeepMatter Desk tracker — the tracker cron appends its snapshot
      // each weekday evening (~19:39 ET); the 8pm refresh picks it up
      // and the 8am refresh re-reads the same files. A missing or
      // unreadable latest.json keeps the stored doc.
      await syncDeskSnapshot(ctx);

      const logNote =
        [
          failed.length ? `failed: ${failed.join(",")}` : null,
          valuationQuarantines.length ? `valuation gate: ${valuationQuarantines.slice(0, 6).join(" · ")}` : null,
        ]
          .filter(Boolean)
          .join(" | ") || null;
      await db.insert(schema.refreshLog).values({ at: now, okCount: updated, failCount: failed.length, note: logNote });
      const oldLogs = await db.select().from(schema.refreshLog).orderBy(asc(schema.refreshLog.id));
      if (oldLogs.length > 50) {
        for (const row of oldLogs.slice(0, oldLogs.length - 50)) {
          await db.delete(schema.refreshLog).where(eq(schema.refreshLog.id, row.id));
        }
      }
      ctx.invalidateQueries();
      return { ok: failed.length < ALL_TICKERS.length, updated, failed, refreshedAt: now.toISOString() };
    },
  }),

  refreshSources: defineAction({
    description: "Sources-only freshness sync for the open dashboard (Ani's 2026-11-12 rule: nothing stale at any time): re-reads every file-backed source — the Desk tracker (latest.json + snapshots.jsonl + baseline), the completed-grades snapshot (grades.json), the daily sleeve markers, the per-name grade-action history, the #72 live strategy track (challenger status.json/ledger.csv + H3 benchmark ledger), the #33 parallel track (hybrid33 status.json/ledger.csv), the C5-V3 track and the per-ticker earnings dates file (earnings_dates.json — each watchlist name's next report date) — and replaces the stored docs, so the Desk grades, Today panel, paper tracks, chart markers and earnings strip follow their source files within one poll cycle instead of waiting for the 8am/8pm full refresh. No quote fetches, no web search, no recomputation; each sync keeps the previously stored doc when its source file is missing or malformed. The grades-dashboard-listener hook wakes the worker the moment grades.json changes to call this; the open client also polls it every 20 seconds through the weekday EOD grades window (15:55–16:35 ET, when the completed run lands) and every 3 minutes otherwise, and immediately when the tab becomes visible again. Provisional intraday grades are refused — only a completed run replaces the stored grades/Desk doc.",
    request: z.object({}),
    response: refreshSourcesResponse,
    privileged: [privileged.readGradesSnapshot, privileged.readGradeMarkers, privileged.readGradeActionsHistory, privileged.readChallengerTrack, privileged.readHybrid33Track, privileged.readH3Ledger, privileged.readC5v3Track, privileged.readDeskTracking, privileged.readEarningsDates],
    async handler(ctx): Promise<z.infer<typeof refreshSourcesResponse>> {
      await syncGradesSnapshot(ctx);
      await syncGradeMarkers(ctx);
      await syncGradeActionsHistory(ctx);
      await syncStrategyTrack(ctx);
      await syncHybrid33Track(ctx);
      await syncC5v3Track(ctx);
      await syncDeskSnapshot(ctx);
      await syncEarningsDates(ctx, true);
      const desk = await loadDesk(ctx);
      return { ok: true, refreshedAt: new Date().toISOString(), deskCapturedAt: desk?.capturedAt ?? null };
    },
  }),

  refreshPrices: defineAction({
    description: "Prices + live valuations update for the open dashboard during market and extended hours: re-fetches the current quote for every watchlist ticker and updates price, day change, prev close, day high/low and as-of in the stored snapshots, AND recomputes every price-driven valuation multiple (P/E, forward P/E, PEG, P/S, EV / fwd sales and forward P/S on NTM consensus revenue, EV/Sales, EV/EBITDA) and market cap from that live price over the stored fundamentals (shares, net debt, TTM revenue/EBITDA, EPS, NTM consensus revenue) captured at the last full refresh — so multiples, sector medians and CHEAP/RICH verdicts move on the same 90-second poll as prices (plus a 'live prices' refresh-log row so the board's Updated time advances). The fundamentals themselves (valuationAsOf) change only at the full refresh. Quote source is ctx.tool.finance_ticker with a Yahoo Finance chart-API fallback for symbols its resolver misses; a ticker is reported failed only when both sources miss. Day change, change % and prev close are never taken from the quote: all three are derived from the stored daily series via dailySeriesBases (the prior regular close — the zones file's last_close value — as the one base for every surface; the provider's change field and any prevClose derived from it proved a full session stale on 2026-12-06). It also maintains each snapshot's extended-hours line (extPrice / extChangePercent / extSession / extAsOf): the latest trade of whichever extended session is in progress — pre-market 04:00–09:30, after-hours 16:00–20:00, overnight 20:00–04:00 ET — from Yahoo Finance's v7 quote pre/post-market fields for pre-market / after-hours (CNBC's quote API as their fallback; each print accepted only when its own regular close coheres with the board's fresh price), and for the overnight session from the overnight price writer's file (hidden_files/overnight-prices.json, read through the privileged layer — the file is the only overnight source, so a missing file or entry stores no overnight line), stored only when the trade's / read's own timestamp falls inside the live session and cleared otherwise; the line is display context only and no decision reads it. Never recomputes technicals, grades, the paper trade, the catalyst guard, risk or holdings — those change only on the full refreshDashboard (8am/8pm schedule + Refresh button). The client polls this about every 90 seconds while the market is open or in any extended session (pre-market / after-hours / overnight); it is not scheduled.",
    request: z.object({}),
    response: z.object({ ok: z.boolean(), updated: z.number(), failed: z.array(z.string()), refreshedAt: z.string() }),
    privileged: [privileged.readOvernightPrices],
    async handler(ctx) {
      const db = ctx.db<typeof schema>();
      const rows = await db.select().from(schema.snapshots);
      const stored = new Map(rows.map((r) => [r.ticker, r.payload]));
      const failed: string[] = [];
      let updated = 0;
      const now = new Date();
      // Extended-hours line (see the extended-hours block above):
      // the session in progress is resolved once per poll and the
      // source batches (Yahoo pre/post fields, CNBC extended
      // quotes) are fetched once, shared by every ticker — in the
      // overnight session the writer's file is read once instead.
      // Outside
      // the extended sessions every ticker's ext fields are cleared
      // below, so a finished session's line can never linger into
      // the regular session or the weekend.
      const extSession = extSessionOf(now);
      const extLive = extSession === "pre" || extSession === "post";
      const extYahoo = extLive ? await fetchYahooExtended(ALL_TICKERS) : new Map<string, YahooExt>();
      const extCnbc = extLive ? await fetchCnbcExtended(ALL_TICKERS) : new Map<string, CnbcExt>();
      const extFile = extSession === "overnight" ? await loadOvernightFileQuotes(ctx, now) : new Map<string, OvernightFileQuote>();
      const fetchOne = async (ticker: string): Promise<void> => {
        const text = stored.get(ticker);
        if (text == null) return; // no snapshot yet — the full refresh creates it
        try {
          // Managed provider first; when its resolver misses the symbol
          // (the 2026-11-09 QQQ/MU/SPY/… outage) the Yahoo chart-API
          // fallback supplies the live quote. A ticker lands in
          // `failed` — and shows as "not updating" — only when BOTH
          // sources miss.
          type QuoteShape = { price: number; change: number | null; changePercent: number | null; high: number | null; low: number | null; asOf: string | null };
          let quote: QuoteShape | null = null;
          const payload = JSON.parse(text) as Record<string, unknown>;
          const res = await ctx.tool.finance_ticker(ticker, { interval: "1d" });
          const inst = res.content.instrument;
          // Identity guard (see primaryLooksWrong): a primary whose
          // name brands it a wrapper/namesake, or whose price sits far
          // outside the stored 52-week range of the real instrument,
          // is a wrong-instrument match — Yahoo serves the quote.
          let usePrimary = false;
          if (inst && inst.price != null && !primaryLooksWrong(inst.name)) {
            const wHi = typeof payload.week52High === "number" ? payload.week52High : null;
            const wLo = typeof payload.week52Low === "number" ? payload.week52Low : null;
            usePrimary = !(wHi != null && wLo != null && (inst.price > wHi * 1.6 || inst.price < wLo * 0.55));
          }
          if (usePrimary && inst && inst.price != null) {
            quote = { price: inst.price, change: inst.change ?? null, changePercent: inst.change_percent ?? null, high: inst.high ?? null, low: inst.low ?? null, asOf: inst.as_of ?? null };
          } else {
            const y = await fetchYahoo(ticker, "1d", "5d");
            if (y) quote = { price: y.price, change: y.change, changePercent: y.changePercent, high: y.high, low: y.low, asOf: y.asOf };
          }
          if (!quote) {
            failed.push(ticker);
            return;
          }
          // Mutate the quote fields on the stored payload, plus the
          // live-recomputed valuation multiples (from the stored
          // fundamentals — see liveValuationPatch): market cap and
          // every price-driven multiple follow this fresh price, so
          // the sector read moves with the poll. Points, EMAs,
          // grades inputs, the fundamentals themselves and
          // valuationAsOf stay exactly as the last full refresh left
          // them.
          const storedPoints = Array.isArray(payload.points) ? (payload.points as Bar[]) : [];
          // Same regular-price resolution as the desk builder
          // (2026-12-16): outside the regular session the completed
          // bar close stands unless the fresh quote is materially
          // away from a lagging stored series (the newer close).
          const regularPrice =
            resolveRegularPrice({ points: storedPoints, quotePrice: quote.price, now }).price ??
            quote.price;
          const liveVal = liveValuationPatch(payload, regularPrice, quote.asOf ?? now.toISOString());
          // The extended-hours line for the session in progress,
          // measured against this fresh regular price; null (cleared)
          // outside the extended sessions or before the name's first
          // trade in the live one. Display only — the quote fields
          // below and every decision downstream stay on the regular
          // session's price. Resolved first because the stored
          // prevClose base depends on whether this name carries a
          // live extended print (see dailySeriesBases).
          const ext = resolveExtQuote(regularPrice, extYahoo.get(ticker), extCnbc.get(ticker), extFile.get(ticker), extSession, now);
          // Day change / prev close from the stored daily series
          // only (see dailySeriesBases): the quote's own change —
          // and any prevClose derived from it — is never the base.
          // The quote values survive only as the fallback for a
          // stored series too short to compute from.
          const bases = dailySeriesBases(storedPoints, regularPrice, now);
          payload.price = regularPrice;
          payload.change = bases ? Math.round((regularPrice - bases.changeBase) * 10000) / 10000 : quote.change;
          payload.changePercent = bases ? ((regularPrice - bases.changeBase) / bases.changeBase) * 100 : quote.changePercent;
          payload.prevClose = bases
            ? Math.round((ext ? bases.lastCompletedClose : bases.changeBase) * 100) / 100
            : quote.change != null
              ? Math.round((regularPrice - quote.change) * 100) / 100
              : (payload.prevClose ?? null);
          payload.dayHigh = quote.high;
          payload.dayLow = quote.low;
          payload.asOf = quote.asOf ?? now.toISOString();
          payload.extPrice = ext?.price ?? null;
          payload.extChangePercent = ext?.changePercent ?? null;
          payload.extSession = ext?.session ?? null;
          payload.extAsOf = ext?.asOf ?? null;
          Object.assign(payload, liveVal);
          await db.update(schema.snapshots).set({ payload: JSON.stringify(payload), asOf: now }).where(eq(schema.snapshots.ticker, ticker));
          updated++;
        } catch {
          failed.push(ticker);
        }
      };
      // Same batched-parallel shape as the full refresh: one call per
      // ticker, chunks of 8.
      for (let i = 0; i < ALL_TICKERS.length; i += 8) {
        await Promise.all(ALL_TICKERS.slice(i, i + 8).map(fetchOne));
      }
      // One sequential retry pass for whatever failed — a transient
      // resolver miss on one poll should not leave a price stale for a
      // whole interval. Tickers still failing after the retry are
      // reported in `failed` and the client surfaces them as not
      // updating instead of claiming them live.
      if (failed.length > 0) {
        const retry = [...failed];
        failed.length = 0;
        for (const ticker of retry) {
          await fetchOne(ticker);
        }
      }
      if (updated > 0) {
        await db.insert(schema.refreshLog).values({ at: now, okCount: updated, failCount: failed.length, note: "live prices" });
      }
      return { ok: updated > 0, updated, failed, refreshedAt: now.toISOString() };
    },
  }),
  getChangeGate: defineAction({
    description: "Lists branch change proposals with their backtest-gate verdicts: Claude/Buddy changes pre-registered on a claude/* branch, whether each beat its dumb baseline properly (after costs, frozen data, repeated on unseen data), and whether it is blocked, passed, approved, or merged to live.",
    request: z.object({}),
    response: z.object({
      proposals: z.array(
        changeProposalSchema.extend({
          verdict: z.object({
            status: z.enum(["registered", "failed", "passed", "approved", "merged"]),
            headline: z.string(),
            effectiveKind: changeKindSchema,
            edgePp: z.number().nullable(),
            unseenEdgePp: z.number().nullable(),
            checks: z.array(z.object({ label: z.string(), ok: z.boolean().nullable(), detail: z.string() })),
            canApprove: z.boolean(),
            canMerge: z.boolean(),
          }),
        }),
      ),
    }),
    async handler(ctx) {
      const rows = await loadChangeProposals(ctx);
      return { proposals: rows.map((p) => ({ ...p, verdict: evaluateChangeGate(p) })) };
    },
  }),

  registerChangeProposal: defineAction({
    description: "Pre-registers a proposed live-system change on a claude/* (or buddy/*) branch before any backtest runs: hypothesis, dumb baseline, metric, required edge in percentage points, sample, minimum sample size, and kill criteria are locked at registration and cannot move after results are seen.",
    request: z.object({
      title: z.string().trim().min(3).max(160),
      branch: z.string().trim().regex(BRANCH_RE, "Branch must look like claude/<topic>"),
      author: z.enum(["Claude", "Buddy"]),
      kind: changeKindSchema,
      activatesSignal: z.boolean(),
      hypothesis: z.string().trim().min(10).max(1000),
      baseline: z.string().trim().min(3).max(500),
      metric: z.string().trim().min(3).max(300),
      requiredEdgePp: z.number().min(0).max(1000),
      sample: z.string().trim().min(3).max(500),
      minSample: z.number().int().min(1).max(1000000),
      killCriteria: z.string().trim().min(3).max(1000),
    }),
    response: z.object({ id: z.number() }),
    async handler(ctx, args) {
      const needsEdge = args.kind !== "repair" || args.activatesSignal;
      if (needsEdge && args.requiredEdgePp <= 0) {
        throw new Error("A signal or doctrine change must pre-register a required edge above 0pp — beating the baseline by nothing is not beating it.");
      }
      const now = new Date();
      const proposal: Omit<ChangeProposal, "id"> = {
        ...args,
        registeredAt: now.toISOString(),
        result: null,
        approvedAt: null,
        mergedAt: null,
        mergeCommit: null,
      };
      const db = ctx.db<typeof schema>();
      const inserted = await db
        .insert(schema.changeProposals)
        .values({ branch: args.branch, payload: JSON.stringify(proposal), createdAt: now, updatedAt: now })
        .returning({ id: schema.changeProposals.id });
      ctx.invalidateQueries();
      return { id: inserted[0]?.id ?? 0 };
    },
  }),

  recordBacktestResult: defineAction({
    description: "Records the one backtest result for a pre-registered branch proposal (candidate vs dumb baseline, unseen-data repeat, costs/frozen-data flags, sample size, tests/parity/secret-scan). A proposal gets exactly one result; retesting after a fail means a new pre-registration.",
    request: z.object({
      id: z.number().int().min(1),
      candidatePct: z.number().min(-10000).max(100000),
      baselinePct: z.number().min(-10000).max(100000),
      unseenCandidatePct: z.number().min(-10000).max(100000).nullable(),
      unseenBaselinePct: z.number().min(-10000).max(100000).nullable(),
      costsIncluded: z.boolean(),
      frozenData: z.boolean(),
      sampleSize: z.number().int().min(0).max(1000000),
      tStat: z.number().min(-1000).max(1000).nullable(),
      testsPass: z.boolean(),
      parityPass: z.boolean(),
      secretScanPass: z.boolean(),
      note: z.string().trim().max(1000),
    }),
    response: z.object({ ok: z.literal(true), status: z.string(), headline: z.string() }),
    async handler(ctx, args): Promise<{ ok: true; status: string; headline: string }> {
      const proposal = await loadChangeProposal(ctx, args.id);
      if (proposal.result) {
        throw new Error("This proposal already has a recorded result. The bar cannot move after the numbers are seen — register a new proposal to retest.");
      }
      const { id: _id, ...result } = args;
      proposal.result = backtestResultSchema.parse({ ...result, runAt: new Date().toISOString() });
      await saveChangeProposal(ctx, proposal);
      const verdict = evaluateChangeGate(proposal);
      return { ok: true, status: verdict.status, headline: verdict.headline };
    },
  }),

  approveChangeProposal: defineAction({
    description: "Records Ani's approval for a branch proposal to go live. Only possible after the backtest gate passes; a failed or unrun proposal cannot be approved.",
    request: z.object({ id: z.number().int().min(1) }),
    response: z.object({ ok: z.literal(true) }),
    async handler(ctx, args): Promise<{ ok: true }> {
      const proposal = await loadChangeProposal(ctx, args.id);
      const verdict = evaluateChangeGate(proposal);
      if (!verdict.canApprove) {
        throw new Error(`Cannot approve: ${verdict.headline}`);
      }
      proposal.approvedAt = new Date().toISOString();
      await saveChangeProposal(ctx, proposal);
      return { ok: true };
    },
  }),

  markChangeMerged: defineAction({
    description: "Records that an approved branch proposal was merged to live, with the merge commit. Only possible after the gate passes and Ani approves.",
    request: z.object({
      id: z.number().int().min(1),
      mergeCommit: z.string().trim().regex(/^[0-9a-f]{7,40}$/i, "Merge commit must be a git hash"),
    }),
    response: z.object({ ok: z.literal(true) }),
    async handler(ctx, args): Promise<{ ok: true }> {
      const proposal = await loadChangeProposal(ctx, args.id);
      const verdict = evaluateChangeGate(proposal);
      if (!verdict.canMerge) {
        throw new Error(`Cannot merge to live: ${verdict.headline}`);
      }
      proposal.mergedAt = new Date().toISOString();
      proposal.mergeCommit = args.mergeCommit.toLowerCase();
      await saveChangeProposal(ctx, proposal);
      return { ok: true };
    },
  }),
} satisfies ActionsModule;
