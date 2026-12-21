// Paper-track file parsing (#72, C5-V3, #33), shared verbatim.
import { z } from "zod";

export const strategySeriesRowSchema = z.object({
  date: z.string(),
  session: z.number(),
  regime: z.string().nullable(),
  w: z.number().nullable(),
  totalValue: z.number(),
  cumReturnPct: z.number(),
  drawdownPct: z.number(),
  spyCumReturnPct: z.number(),
  qqqCumReturnPct: z.number(),
  // The session's risk state and the basket the track actually held,
  // read from the ledger's own `riskon` column and its notes (the
  // rotation-performance chart's shading + switch markers). Risk-off
  // sessions hold QQQ by the system's own rule; a risk-on session
  // holds the leader its note names ("Rotation leader at prior
  // close: X"). Defaults keep payloads stored before this edit
  // parseable until the next sync replaces them.
  riskOn: z.boolean().default(false),
  basket: z.enum(["Builders", "Chips", "Memory", "QQQ"]).nullable().default(null),
});
export const strategyTrackSchema = z.object({
  totalValue: z.number(),
  cash: z.number(),
  peakValue: z.number(),
  // Drawdown as a signed percent (0 = at peak), converted from the
  // track's recorded fraction.
  drawdownPct: z.number(),
  lastRegime: z.string().nullable(),
  lastW: z.number().nullable(),
  sessionsSinceStart: z.number(),
  firstSession: z.string().nullable(),
  inceptionDate: z.string().nullable(),
  judgementDate: z.string().nullable(),
  dataStatus: z.string().nullable(),
  lastProcessedDate: z.string().nullable(),
  // What the paper track actually holds right now (ticker → shares),
  // read verbatim from the track status file's `holdings` map — the
  // board's strategy stance line ("sitting in QQQ" / "holding the
  // leading group") is phrased from this, never inferred.
  holdings: z.array(z.object({ ticker: z.string(), shares: z.number() })).default([]),
  // The track's own next-session leader note (its status file carries
  // a `last_leader_asof_<date>_close` block naming the group that
  // would lead if the next session turns risk-on, by trailing-20d
  // strength). Read verbatim; null when the file carries no such
  // block. Defaults keep payloads stored before this edit parseable.
  nextLeader: z.object({ group: z.string(), forDate: z.string().nullable(), asOf: z.string() }).nullable().default(null),
  series: z.array(strategySeriesRowSchema),
  // H3 paper value series (benchmark line only), from its ledger.csv.
  h3Series: z.array(z.object({ date: z.string(), totalValue: z.number() })),
});
export type StrategyTrack = z.infer<typeof strategyTrackSchema>;

// One source of truth for the displayed #72 regime gate. The status
// file's explicit INDEX / RISK-OFF / RISK-ON labels win. Other labels
// (notably VOL, the challenger track's risk-on leg name) and a missing
// label defer to the last ledger row's recorded riskOn flag; only when
// neither exists may a caller-supplied fallback (the risk-transfer
// doc's gate) speak. Null means the stance is genuinely unknown:
// donut/Today hide or name the raw state, and the buy gate stays off.
export type RegimeTrackLike = {
  lastRegime: string | null;
  series?: readonly { riskOn: boolean }[] | null;
} | null | undefined;

export function regimeOnOf(
  track: RegimeTrackLike,
  fallbackGateOn?: boolean | null,
): boolean | null {
  const regime = track?.lastRegime ?? null;
  if (regime === "INDEX" || regime === "RISK-OFF") return false;
  if (regime === "RISK-ON") return true;
  const series = track?.series ?? null;
  const lastRow = series && series.length > 0 ? series[series.length - 1] : null;
  if (lastRow) return lastRow.riskOn;
  return fallbackGateOn ?? null;
}

export const challengerStatusFileSchema = z.object({
  total_value: z.number(),
  cash: z.number(),
  peak_value: z.number(),
  drawdown: z.number(),
  last_regime: z.string().nullable().optional(),
  last_w: z.number().nullable().optional(),
  sessions_since_start: z.number(),
  first_session: z.string().nullable().optional(),
  inception_date: z.string().nullable().optional(),
  judgement_date: z.string().nullable().optional(),
  data_status: z.string().nullable().optional(),
  last_processed_date: z.string().nullable().optional(),
});

// Minimal CSV reader for the tracks' ledger files: header row + plain
// comma-separated values (the ledger writers emit no quoted fields with
// embedded commas in the columns read here; the notes column is never
// read). Returns one record per row keyed by header name.
export function parseCsv(content: string): Array<Record<string, string>> {
  const lines = content.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return [];
  const headers = (lines[0] ?? "").split(",").map((h) => h.trim());
  const out: Array<Record<string, string>> = [];
  for (const line of lines.slice(1)) {
    const cells = line.split(",");
    const rec: Record<string, string> = {};
    headers.forEach((h, i) => {
      rec[h] = (cells[i] ?? "").trim();
    });
    out.push(rec);
  }
  return out;
}
export function csvNum(v: string | undefined): number | null {
  if (v == null || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

// The paper tracks record their risk-on leg as "VOL" (first seen
// 2026-12-21; every prior session was INDEX) and risk-off as
// "INDEX". Normalize to the board's RISK-ON / INDEX vocabulary at
// parse time so every consumer (donut, Today line, regimeOn gates)
// reads the same stance; without this a VOL day read as unknown /
// market-weak everywhere except the donut's ledger fallback.
export function normalizeRegime(v: string | null | undefined): string | null {
  if (v == null || v === "") return null;
  return v === "VOL" ? "RISK-ON" : v;
}

export function parseStrategyTrack(
  statusContent: string,
  ledgerContent: string,
  h3LedgerContent: string | null,
): StrategyTrack | null {
  try {
    const rawStatus = JSON.parse(statusContent) as Record<string, unknown>;
    const status = challengerStatusFileSchema.parse(rawStatus);
    // Holdings + next-leader live outside the strict status schema
    // (the leader block's key embeds its as-of date), so they are read
    // from the raw file JSON, verbatim.
    const holdings: StrategyTrack["holdings"] = [];
    const rawHoldings = rawStatus["holdings"];
    if (rawHoldings != null && typeof rawHoldings === "object" && !Array.isArray(rawHoldings)) {
      for (const [ticker, shares] of Object.entries(rawHoldings as Record<string, unknown>)) {
        if (typeof shares === "number" && Number.isFinite(shares)) holdings.push({ ticker, shares });
      }
    }
    let nextLeader: StrategyTrack["nextLeader"] = null;
    for (const key of Object.keys(rawStatus)) {
      const m = /^last_leader_asof_(\d{4}-\d{2}-\d{2})_close$/.exec(key);
      if (!m) continue;
      const block = rawStatus[key];
      if (block == null || typeof block !== "object") continue;
      for (const [k, v] of Object.entries(block as Record<string, unknown>)) {
        if (k.startsWith("leader_for_") && typeof v === "string" && v) {
          const forDate = /^leader_for_(\d{4}-\d{2}-\d{2})_/.exec(k)?.[1] ?? null;
          nextLeader = { group: v, forDate, asOf: m[1]! };
        }
      }
    }
    const series: StrategyTrack["series"] = [];
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      const totalValue = csvNum(row["total_value"]);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
      // Risk state from the ledger's own `riskon` column; the held
      // basket follows the system's rule — risk-off holds QQQ, a
      // risk-on session holds the leader named in its own note.
      const riskOn = (row["riskon"] ?? "").trim().toLowerCase() === "true";
      const leader = /Rotation leader at prior close: (Builders|Chips|Memory)/.exec(row["notes"] ?? "")?.[1];
      const basket: StrategyTrack["series"][number]["basket"] = riskOn
        ? leader === "Builders" || leader === "Chips" || leader === "Memory"
          ? leader
          : null
        : "QQQ";
      series.push({
        date,
        session: csvNum(row["session"]) ?? series.length,
        regime: normalizeRegime(row["regime"] ? row["regime"] : null),
        w: csvNum(row["w"]),
        totalValue,
        cumReturnPct: (csvNum(row["cum_return"]) ?? 0) * 100,
        drawdownPct: (csvNum(row["drawdown"]) ?? 0) * 100,
        spyCumReturnPct: (csvNum(row["spy_cum_return"]) ?? 0) * 100,
        qqqCumReturnPct: (csvNum(row["qqq_cum_return"]) ?? 0) * 100,
        riskOn,
        basket,
      });
    }
    series.sort((a, b) => a.date.localeCompare(b.date));
    const h3Series: StrategyTrack["h3Series"] = [];
    if (h3LedgerContent) {
      for (const row of parseCsv(h3LedgerContent)) {
        const date = row["date"] ?? "";
        const totalValue = csvNum(row["total_value"]);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
        h3Series.push({ date, totalValue });
      }
      h3Series.sort((a, b) => a.date.localeCompare(b.date));
    }
    return {
      totalValue: status.total_value,
      cash: status.cash,
      peakValue: status.peak_value,
      drawdownPct: status.drawdown * 100,
      lastRegime: normalizeRegime(status.last_regime),
      lastW: status.last_w ?? null,
      sessionsSinceStart: status.sessions_since_start,
      firstSession: status.first_session ?? null,
      inceptionDate: status.inception_date ?? null,
      judgementDate: status.judgement_date ?? null,
      dataStatus: status.data_status ?? null,
      lastProcessedDate: status.last_processed_date ?? null,
      holdings,
      nextLeader,
      series,
      h3Series,
    };
  } catch {
    return null;
  }
}


export const c5v3SeriesRowSchema = z.object({
  date: z.string(),
  totalValue: z.number(),
  cumReturnPct: z.number(),
});
export const c5v3TrackSchema = z.object({
  cash: z.number(),
  totalValue: z.number(),
  started: z.boolean(),
  firstResetDate: z.string().nullable(),
  judgementDate: z.string().nullable(),
  sessionsSinceStart: z.number(),
  openPosition: z.string().nullable(),
  dataStatus: z.string().nullable(),
  series: z.array(c5v3SeriesRowSchema),
});
export type C5v3Track = z.infer<typeof c5v3TrackSchema>;

export const c5v3StatusFileSchema = z.object({
  cash: z.number(),
  total_value: z.number(),
  started: z.boolean(),
  first_reset_date: z.string().nullable().optional(),
  judgement_date: z.string().nullable().optional(),
  sessions_since_start: z.number(),
  open_position: z.string().nullable().optional(),
  holdings: z
    .object({ sleeve_ticker: z.string().nullable().optional() })
    .nullable()
    .optional(),
  data_status: z.string().nullable().optional(),
});

export function parseC5v3Track(statusContent: string, ledgerContent: string): C5v3Track | null {
  try {
    const status = c5v3StatusFileSchema.parse(JSON.parse(statusContent));
    const series: C5v3Track["series"] = [];
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      const totalValue = csvNum(row["total_value"]);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || totalValue == null) continue;
      series.push({ date, totalValue, cumReturnPct: (totalValue / 10000 - 1) * 100 });
    }
    series.sort((a, b) => a.date.localeCompare(b.date));
    return {
      cash: status.cash,
      totalValue: status.total_value,
      started: status.started,
      firstResetDate: status.first_reset_date ?? null,
      judgementDate: status.judgement_date ?? null,
      sessionsSinceStart: status.sessions_since_start,
      openPosition: status.open_position ?? status.holdings?.sleeve_ticker ?? null,
      dataStatus: status.data_status ?? null,
      series,
    };
  } catch {
    return null;
  }
}

// Read the fresh C5-V3 track files through the privileged handler and
// replace the stored state. Any failure (files missing, malformed)
// keeps the previously stored state untouched.

export const hybrid33TrackSchema = z.object({
  totalValue: z.number(),
  // Cumulative return since the track's $10,000 inception, as a signed
  // percent (from the ledger's last cum_return row).
  cumReturnPct: z.number(),
  // Drawdown as a signed percent (0 = at peak), converted from the
  // track's recorded fraction.
  drawdownPct: z.number(),
  sessionsSinceStart: z.number(),
  lastRegime: z.string().nullable(),
  lastProcessedDate: z.string().nullable(),
});
export type Hybrid33Track = z.infer<typeof hybrid33TrackSchema>;

export function parseHybrid33Track(statusContent: string, ledgerContent: string): Hybrid33Track | null {
  try {
    const status = challengerStatusFileSchema.parse(JSON.parse(statusContent));
    let cumReturnPct: number | null = null;
    for (const row of parseCsv(ledgerContent)) {
      const date = row["date"] ?? "";
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) continue;
      const cum = csvNum(row["cum_return"]);
      if (cum != null) cumReturnPct = cum * 100;
    }
    // Fallback when the ledger carries no cum_return rows: derive from
    // the recorded value against the track's $10,000 inception.
    if (cumReturnPct == null) cumReturnPct = (status.total_value / 10000 - 1) * 100;
    return {
      totalValue: status.total_value,
      cumReturnPct,
      drawdownPct: status.drawdown * 100,
      sessionsSinceStart: status.sessions_since_start,
      lastRegime: normalizeRegime(status.last_regime),
      lastProcessedDate: status.last_processed_date ?? null,
    };
  } catch {
    return null;
  }
}

// Read the fresh hybrid33 track files through the privileged handler
// and replace the stored state. Any failure (files missing, malformed)
// keeps the previously stored state untouched.
