// Stock Dashboard — mobile-first trading board for Ani.
// Cached data renders instantly; Refresh updates prices in place.
// Green/red are reserved for direction and status only.

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
Bar,
Brush,
CartesianGrid,
ComposedChart,
Customized,
Line,
ResponsiveContainer,
XAxis,
YAxis,
} from "recharts";
import {
  DashboardRuntimeProvider,
  useDashboardApi,
  useDashboardRuntime,
  type DashboardApi,
  type DashboardCapabilities,
  type DashboardData,
  type TickerDetail,
} from "./api";
import { CHIP_ROW_GAP, barAtOrNext, barEnd, gradeOn, gradeStepsByBar, intradayMarkerBarKey, layoutGradeChips, newGradeOf, resolveMarkerBars, withChipRoom, type BarSteps, type ChipLayout } from "./compose/marker-place";
import { buildRotationDonut } from "./compose/rotation";
import { buyPillText, buyTriggerLine, gradePriceDropLine, lastUpgradeDates, rankBuyCandidates, recentPriceMove } from "./compose/buy-candidates";
import { axisLabel, chartDomain, niceTicks } from "./compose/chart";
import { downsideLine, downsideReferences } from "./compose/zones";
import { displayGradeChangeWhy } from "./compose/desk-doc";
import { ACTION_COLORS, ACTION_INK, actionKindOf, actionPillStyle } from "./compose/action-colors";
import { etParts, extSessionOf, isNyseSession, liveExtPrint } from "./compose/time";

type Dash = DashboardData;
type Snap = Dash["snapshots"][number];
type Detail = TickerDetail;
type GradeMarker = Detail["gradeMarkers"][number];
type Level = Detail["levels"][number];
type Desk = NonNullable<Dash["desk"]>;
type Today = Dash["today"];
type PeerGroup = Dash["peerGroups"][number];
type TF = "15m" | "1d" | "1w" | "1mo";

// Deep link: ?ticker=<SYMBOL> opens that ticker's chart detail, as if
// tapped through to it. A tf param (older alert links carry tf=15m) is
// accepted but deliberately NOT applied: every chart opens on the
// 15-minute timeframe by default (Ani, 2026-12-17) and the timeframe
// is switched manually from there. Without a ticker param this returns null and the
// board opens normally. Ticker existence on the board is checked by the
// caller once the dashboard data has loaded.
function parseDeepLink(): { ticker: string } | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  const rawTicker = params.get("ticker");
  if (!rawTicker) return null;
  const ticker = rawTicker.trim().toUpperCase();
  if (!ticker) return null;
  return { ticker };
}
// One bar shape for every timeframe (daily, weekly, monthly candles
// with per-bar EMAs, all computed server-side).
type ChartBar = Detail["bars"][number];

const UP = "#2fbf71";
const DOWN = "#f0524d";
const AMBER = "#e8a33d";
const EMA9C = "#4cc3ff";
const EMA21C = "#e8a33d";
// Weekly 200 EMA — a quiet muted violet, deliberately softer than the
// EMA lines: it is slow context, not a trading line. Weekly view
// only, and only where 200 weekly bars of history exist.
const EMA200C = "#9b8ec4";
// Live price line — a pink no other chart element uses (zones are
// green/red/amber, EMAs sky/amber/violet, VWAP
// grey). Drawn THIN and dashed at reduced opacity (2026-12-07: the
// solid full-weight line overwhelmed the candles) — it is a
// reference marker for the current trade, not chart data, so it
// recedes behind the candles and EMAs while staying findable.
const LIVEC = "#ff4d9d";
// The live line's payload: the price the name is trading at NOW —
// one price, no session wording anywhere (Ani, 2026-12-06: "the
// price should always be the live price"). `stale` marks an
// overnight read older than ~40 minutes in the live session: the
// line still draws, visibly aged (muted) — the muting is the only
// staleness signal, never a label. Decisions still run off the
// regular close, which the close marker and the zones keep carrying.
type LiveLine = { price: number; stale?: boolean };

export function fmt(n: number | null | undefined, d = 2): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
}
function pct(n: number | null | undefined, d = 1): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return `${n >= 0 ? "+" : ""}${n.toFixed(d)}%`;
}
function timeET(iso: string | null): string {
  if (!iso) return "never";
  try {
    return new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(iso));
  } catch {
    return iso;
  }
}
// Clock-only ET time with seconds — the live-poll "last updated" readout,
// where the advancing seconds are the proof the prices are fresh.
function clockET(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit", second: "2-digit" }).format(new Date(iso));
  } catch {
    return iso;
  }
}
function dateLabel(yyyyMmDd: string): string {
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", { weekday: "short", month: "short", day: "numeric" }).format(d);
}
function shortDate(yyyyMmDd: string | null): string {
  if (!yyyyMmDd) return "—";
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" }).format(d);
}
// "Nov 4" — the Desk plan-date label ("Desk grades · plan Nov 4").
function monDay(yyyyMmDd: string | null): string {
  if (!yyyyMmDd) return "—";
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(d);
}
// Grade tenure, terse: "today" when the grade began on the capture
// date itself (a raw "0d" read as a glitch), whole days under a week
// ("2d"), whole weeks beyond ("3w"). Days are counted from the
// tracker's gradeSince date to the Desk doc's own capture date —
// never to today — so the label can only ever state the tracked span.
function tenureLabel(days: number): string {
  if (days <= 0) return "today";
  return days < 7 ? `${days} day${days === 1 ? "" : "s"} at this grade` : `${Math.floor(days / 7)} weeks at this grade`;
}
function deskTenure(desk: Desk, ticker: string): string | null {
  const since = desk.gradeSince?.[ticker];
  if (!since || !desk.capturedAt) return null;
  const days = Math.round((Date.parse(desk.capturedAt.slice(0, 10)) - Date.parse(since)) / 86400000);
  if (!Number.isFinite(days) || days < 0) return null;
  return tenureLabel(days);
}
// Sizes are always shares or % of account on this board — never dollars.
function sharesFmt(n: number | null | undefined): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return n.toLocaleString("en-US", { maximumFractionDigits: 2 });
}
function weekTick(yyyyMmDd: string): string {
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(d);
}
function monthTick(yyyyMmDd: string): string {
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(d);
}
function shortDateMY(yyyyMmDd: string): string {
  // "Oct 14 '25" — compact true-date label for the anchored entry marker.
  const d = new Date(`${yyyyMmDd}T12:00:00`);
  const mon = new Intl.DateTimeFormat("en-US", { month: "short" }).format(d);
  return `${mon} ${d.getDate()} '${String(d.getFullYear()).slice(2)}`;
}
// The market's state by the shared clock (NYSE holidays are closed all
// day), so the badge, the polls and the prices can never disagree.
const MARKET_STATE = { regular: "Open", pre: "Pre-market", post: "After hours", overnight: "Overnight", closed: "Closed" } as const;
function marketState(): string {
  return MARKET_STATE[extSessionOf(new Date())];
}
// The ET clock as parts (trading-day flag + minutes since midnight), for
// the closing-window banner: the last ~15 minutes of the regular
// session are the decision moment, when a level in play stops being
// a touch and becomes a close.
function etNowParts(): { tradingDay: boolean; minutes: number } {
  const { key, minutes } = etParts(new Date());
  return { tradingDay: isNyseSession(key), minutes };
}
// "in 3 trading days"; for a date the market is closed, the sessions left
// before it ("Jan 1 · 1 trading day left before it").
function tradingDaysText(date: string, n: number): string {
  if (n === 0) return isNyseSession(date) ? "today" : "no trading day left before it";
  const days = `${n} trading day${n === 1 ? "" : "s"}`;
  return isNyseSession(date) ? `in ${days}` : `${days} left before it`;
}
function dirColor(n: number | null | undefined): string {
  if (n == null || n === 0) return "var(--dim)";
  return n > 0 ? UP : DOWN;
}

// ---------------------------------------------------------------------------
// Candlestick shape for Recharts Bar with a [low, high] range dataKey
// ---------------------------------------------------------------------------
function CandleShape(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  payload?: { open: number | null; close: number | null; high: number | null; low: number | null };
}) {
  const { x = 0, y = 0, width = 6, height = 0, payload } = props;
  if (!payload || payload.open == null || payload.close == null || payload.high == null || payload.low == null) return null;
  const range = payload.high - payload.low;
  if (range <= 0 || height <= 0) return null;
  const pxPer = height / range;
  const upDay = payload.close >= payload.open;
  const color = upDay ? UP : DOWN;
  const bodyTop = y + (payload.high - Math.max(payload.open, payload.close)) * pxPer;
  const bodyH = Math.max(1.5, Math.abs(payload.close - payload.open) * pxPer);
  const cx = x + width / 2;
  return (
    <g>
      <line x1={cx} x2={cx} y1={y} y2={y + height} stroke={color} strokeWidth={1} />
      <rect x={x + 0.5} y={bodyTop} width={Math.max(2, width - 1)} height={bodyH} fill={color} />
    </g>
  );
}

// Chart markers drawn through the same Customized layer. Two kinds:
// - SLEEVE markers (origin "sleeve") — the paper track's actual trades:
//   Buy = green triangle under the bar, Sell = red triangle over it,
//   Trim = amber triangle + label over it. Hold markers are NOT drawn —
//   the held state lives in the grades view, and a long hold (MU: a
//   year) otherwise buries the chart in dots that carry no new
//   information. Only Buy / Sell / Trim arrows render.
// - GRADE CHIPS — Ani Dec 31, 2026: only where the grade became a new
//   one (the first grade counts), the NEW letter only, aligned by date.
//   No grade strip/blocks, no arrows, no Desk-transition overlay. Which
//   letters a weekly or monthly bar shows, and where a chip stands when
//   many crowd together, is decided once for both pages and every
//   timeframe in compose/marker-place.ts ("Grade chips on every
//   timeframe"). This layer only draws what was placed there.
// Markers are positioned BY DATE (barDate resolved server-side per
// timeframe); the trade-log Adj Close in the file is never used for
// placement.
// The one letter a sleeve marker may carry is the NEW grade at a
// session where the grade changed (server-supplied `gradeLabel`) —
// nowhere else.
//
// `anchored` markers are the one exception to strict by-date placement,
// and they are labelled as what they are: the still-open position's
// entry Buy when it predates the daily series entirely (MU's entry,
// 2025-10-15, is 8 sessions before the provider's ~260-bar daily cap,
// so it has NO daily bar). The marker is anchored to the FIRST bar of
// the daily series — a fixed bar — with a dashed outline and its TRUE
// date on a label chip. Because the anchor is a bar, not the visible
// window, the marker moves with the candles under pan/zoom and never
// slides along the window edge (the previous edge-pin rode the window's
// first bar, so the Buy visibly travelled as the user dragged — and at
// 12px in dead space at the corner it barely read as a signal at all).
// Tapping it opens the real marker.
type PlacedMarker = GradeMarker & { barDate: string; anchored?: boolean; bar?: BarSteps<GradeMarker> };

const priceTicks = (domain: [number, number]): number[] => niceTicks(domain).filter((v) => v >= 0);

// The plot's width follows the wrapper: 46 px price axis, 4 px margin.
// `ready` turns true once the wrapper is on the page: the 15-minute chart
// first waits for its bars, and a width read before that stays a guess.
const PLOT_SIDE = 50;
const PLOT_HEIGHT = 256;
function usePlotWidth(ref: { current: HTMLDivElement | null }, ready: boolean): number {
  const [width, setWidth] = useState(330);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const read = () => setWidth(Math.max(120, el.clientWidth - PLOT_SIDE));
    read();
    const seen = new ResizeObserver(read);
    seen.observe(el);
    return () => seen.disconnect();
  }, [ref, ready]);
  return width;
}

// The dates in view and the grade in force at both ends, so every window
// tells its grade, also one in which nothing changed.
function RangeCaption({ from, to, before, after, hidden }: { from: string; to: string; before: string | null; after: string | null; hidden: number }) {
  const letter = (g: string | null) =>
    g == null ? null : (
      <span className="mr-1 inline-block rounded px-1 font-bold" style={{ background: gradeInk(g).bg, color: gradeInk(g).fg }}>
        {g}
      </span>
    );
  return (
    <span className="mono ml-auto text-right text-[11px] text-[var(--dim)]" aria-label={`From ${from}, grade ${before ?? "none"}, to ${to}, grade ${after ?? "none"}`}>
      {letter(before)}
      {from} → {letter(after)}
      {to}
      {hidden > 0 && <span className="block">{hidden} more {hidden === 1 ? "bar" : "bars"} with a new grade, zoom in</span>}
    </span>
  );
}

function GradeMarkersLayer(rawProps: unknown) {
  const props = rawProps as {
    xAxisMap?: Record<string, { scale: ((v: string) => number | undefined) & { bandwidth?: () => number } }>;
    yAxisMap?: Record<string, { scale: (v: number) => number }>;
    markers?: PlacedMarker[];
    gradeChips?: ChipLayout<GradeMarker>; // not "layout": the chart hands every layer a prop of that name
    barsByDate?: Map<string, { high: number | null; low: number | null; close: number | null }>;
    domain?: [number, number];
    onTap?: (m: PlacedMarker) => void;
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.markers || !props.barsByDate || !props.onTap) return null;
  const bw = xScale.bandwidth ? xScale.bandwidth() : 7;
  const xRange = (xScale as { range?: () => number[] }).range?.() ?? null;
  const clampCx = (cx: number, half: number) =>
    xRange && xRange.length >= 2 ? Math.min(Math.max(cx, Math.min(...xRange) + half + 2), Math.max(...xRange) - half - 2) : cx;
  const floor = props.domain ? yScale(props.domain[0]) : 0;
  const layout = props.gradeChips;
  return (
    <g>
      {/* A chip that stands higher up stands on a thin pole on its own bar. */}
      {layout?.chips.map((c) => {
        const x = xScale(c.bar.barDate);
        return x == null || c.level === 0 ? null : (
          <line key={`pole-${c.bar.barDate}`} x1={x + bw / 2} x2={x + bw / 2} y1={floor} y2={floor - c.level * (layout.size.h + CHIP_ROW_GAP)} stroke="var(--dim)" strokeWidth={1} strokeOpacity={0.7} />
        );
      })}
      {layout?.chips.map((c) => {
        const x = xScale(c.bar.barDate);
        if (x == null) return null;
        const { h, font, width } = layout.size;
        const last = c.bar.steps[c.bar.steps.length - 1]!;
        const wide = Math.max(...c.bar.shown.map((s) => width(newGradeOf(s))));
        const cx = clampCx(x + bw / 2, wide / 2);
        const said = c.bar.opening
          ? `Grade ${newGradeOf(last)} where this view begins, since ${last.date}`
          : c.bar.steps.map((s) => `Grade changed to ${newGradeOf(s)} on ${s.date}`).join(", ");
        return (
          <g key={`chip-${c.bar.barDate}`} onClick={() => props.onTap!({ ...last, barDate: c.bar.barDate, bar: c.bar })} style={{ cursor: "pointer" }} role="button" aria-label={said}>
            {c.bar.shown.map((s, k) => {
              const g = newGradeOf(s);
              const ink = gradeInk(g);
              const w = width(g);
              const y = floor - (c.level + k + 1) * (h + CHIP_ROW_GAP);
              return (
                <g key={k}>
                  {/* Paler and dashed where it only says what was already in force. */}
                  <rect x={cx - w / 2} y={y} width={w} height={h} rx={3.5} fill={ink.bg} fillOpacity={c.bar.opening ? 0.35 : 1} stroke={c.bar.opening ? ink.bg : ink.fg} strokeWidth={1} strokeDasharray={c.bar.opening ? "2.5 2" : undefined} />
                  <text x={cx} y={y + h / 2 + font * 0.36} textAnchor="middle" fontSize={font} fontWeight={800} fill={c.bar.opening ? "var(--text)" : ink.fg}>
                    {g}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
      {props.markers.map((m, i) => {
        // Defensive: Hold markers never render on the chart, even if a
        // caller passes one through (DetailView already filters them).
        if (m.type === "Hold") return null;
        const bar = props.barsByDate!.get(m.barDate);
        if (!bar) return null;
        const x = xScale(m.barDate);
        if (x == null) return null;
        const cx = clampCx(x + bw / 2, 16);
        if (m.type === "GradeChange") return null;       // drawn above, as chips
        const upTri = m.type === "Buy";
        // The triangle hangs off its bar's own extreme (low for a
        // Buy, high for a Sell/Trim) — a data price, projected
        // through this render's scale. When a manual axis rescale
        // puts that extreme outside the domain, the marker is off
        // the plot together with its candle and skips whole; the
        // pre-fix code clamped the triangle into magic pixel bounds
        // (9 / 10000), which pinned it to the chart's edge, detached
        // from its bar, whenever the domain moved.
        const anchorPrice = upTri ? (bar.low ?? bar.close) : (bar.high ?? bar.close);
        if (anchorPrice == null) return null;
        if (props.domain && (anchorPrice < props.domain[0] || anchorPrice > props.domain[1])) return null;
        const cy = yScale(anchorPrice) + (upTri ? 11 : -11);
        // Anchored (pre-series) entries draw bigger, with a labelled
        // chip, so the position's entry reads as a first-class signal
        // instead of a speck at the corner.
        const hw = m.anchored ? 9 : 7.5;
        const th = m.anchored ? 9 : 8.5;
        const tb = m.anchored ? 7 : 6.5;
        const pts = upTri
          ? `${cx},${cy - th} ${cx - hw},${cy + tb} ${cx + hw},${cy + tb}`
          : `${cx},${cy + th} ${cx - hw},${cy - tb} ${cx + hw},${cy - tb}`;
        const fill = ACTION_INK[actionKindOf(m.type)];
        const stroke = fill;
        // Grade label: only at a session where the grade CHANGED, showing
        // the new grade (server-computed `gradeLabel`, null elsewhere —
        // no grade letters anywhere else on the chart). Anchored entries
        // carry it inside their date chip; other arrows draw the letter
        // just outside the triangle (below a Buy, above a Sell/Trim).
        const label = m.anchored
          ? `${m.type.toUpperCase()}${m.gradeLabel ? ` · ${m.gradeLabel}` : ""} · ${shortDateMY(m.date)} · before daily bars`
          : null;
        const labelW = label ? label.length * 5.6 + 10 : 0;
        return (
          <g key={i} onClick={() => props.onTap!(m)} style={{ cursor: "pointer" }} role="button" aria-label={`${m.type} marker ${m.date}${m.anchored ? " (before this chart's daily bars — anchored to the first daily bar with its true date)" : ""}`}>
            <polygon
              points={pts}
              fill={fill}
              fillOpacity={m.anchored ? 0.9 : 1}
              stroke={m.anchored ? "var(--text)" : stroke}
              strokeWidth={m.anchored ? 1.4 : 0.5}
              strokeDasharray={m.anchored ? "3 2" : undefined}
            />
            {m.type === "Trim" && (
              <text x={cx} y={cy + 17} textAnchor="middle" fontSize={8} fill={ACTION_INK.trim} fontWeight={700}>
                TRIM
              </text>
            )}
            {m.gradeLabel && !m.anchored && (
              <text
                x={cx}
                y={upTri ? cy + tb + 11 : cy - th - 3}
                textAnchor="middle"
                fontSize={9}
                fontWeight={700}
                fill={stroke}
                stroke="var(--bg)"
                strokeWidth={3}
                style={{ paintOrder: "stroke" }}
              >
                {m.gradeLabel}
              </text>
            )}
            {label && (
              <g>
                <rect x={cx + hw + 4} y={cy - 8} width={labelW} height={16} rx={4} fill="var(--bg)" fillOpacity={0.88} stroke={fill} strokeWidth={0.75} />
                <text x={cx + hw + 9} y={cy + 3.5} textAnchor="start" fontSize={9} fill={fill} fontWeight={700}>
                  {label}
                </text>
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
}


// Grade colours — same on chips and timeline, both surfaces.
// High contrast by design (Ani Dec 31, 2026: grades weren't clear).
function gradeInk(grade: string): { bg: string; fg: string } {
  if (grade === "A+") return { bg: "#15803d", fg: "#ffffff" };
  if (grade === "A") return { bg: "#4ade80", fg: "#052e16" };
  if (grade === "B") return { bg: "#f59e0b", fg: "#1c1005" };
  return { bg: "#475569", fg: "#ffffff" };
}

// ---------------------------------------------------------------------------
// Plot-rect projection helpers — shared by every Customized overlay
// layer. THE invariant (Ani, 2026-11-18: "make sure everything stays
// scaled"): an overlay is a function of DATA coordinates only — a
// price, a date — projected through the axis scales Recharts hands
// the layer for THIS render, and clipped to the plot rectangle
// Recharts reports in `offset`. No layer keeps a position in pixels
// across renders, and no layer clamps a data value into the domain
// before projecting it. Both charts' YAxis carries
// allowDataOverflow, so the scale's domain IS the `domain` prop
// every layer receives, under every transform — pan, zoom, brush,
// right-axis drag rescaling and timeframe switches re-project every
// overlay from data on the same render, in registration with the
// candles and EMA lines.
// ---------------------------------------------------------------------------
type PlotRect = { left: number; top: number; right: number; bottom: number };
type LayerScaleProps = {
  xAxisMap?: Record<string, { scale: ((v: string) => number | undefined) & { bandwidth?: () => number } }>;
  yAxisMap?: Record<string, { scale: (v: number) => number }>;
  offset?: { left: number; top: number; width: number; height: number };
  domain?: [number, number];
};

// The plot rectangle for a layer: Recharts' own offset when present
// (exact, window-independent), else reconstructed from the scales —
// the y edges from the domain through the y scale, the x edges from
// the first/last visible category.
function plotRectOf(
  props: LayerScaleProps,
  xScale: ((v: string) => number | undefined) & { bandwidth?: () => number },
  yScale: (v: number) => number,
  firstKey?: string,
  lastKey?: string,
): PlotRect | null {
  if (props.offset && props.offset.width > 0 && props.offset.height > 0) {
    const { left, top, width, height } = props.offset;
    return { left, top, right: left + width, bottom: top + height };
  }
  if (!props.domain || !firstKey || !lastKey) return null;
  const x0 = xScale(firstKey);
  const x1 = xScale(lastKey);
  if (x0 == null || x1 == null) return null;
  const bw = xScale.bandwidth ? xScale.bandwidth() : 0;
  return { left: x0, top: yScale(props.domain[1]), right: x1 + bw, bottom: yScale(props.domain[0]) };
}

// ---------------------------------------------------------------------------
// Support/resistance zones — drawn from the zonesTrendlines payload,
// which the server reads verbatim from the live system's
// zones_trendlines.json (the file's own construction: fractal swing
// pivots clustered within 0.5×ATR(14) on full history for the daily
// zones, on each timeframe's own bars for weekly/monthly). Zones are
// translucent bands BEHIND the candles spanning the full plot width.
// Trendlines no longer draw on any chart (Ani, 2026-12-17: "your
// trendline looks wrong so remove trendlines") — the zones carry the
// decision levels on the chart. The payload still carries the file's
// trendline data for the server-side buy-line trigger; nothing in
// this component reads it.
// ---------------------------------------------------------------------------
type ZT = NonNullable<Detail["zonesTrendlines"]>;
type DecisionStripData = NonNullable<Detail["decisionStrip"]>;
type ZoneBandDraw = { kind: "support" | "resistance" | "inside" | "target"; lo: number; hi: number; label: string };
// ---------------------------------------------------------------------------
// Which zones draw — the rebuilt nightly chart standard (2026-12-06,
// build_charts.py in the stock-analysis goal, after Ani called the old
// charts "not convincing enough" and then "too messy and useless"):
// ONLY the two nearest support zones below the close and the two
// nearest resistance zones above it, from the zones FILE's own lists
// for the displayed timeframe (daily zones on the daily view, weekly
// zones on weekly, monthly on monthly), each labelled with its price
// range and touch count — plus the zone the close sits inside, when
// there is one. No saved level lines, no calculated pivots, no
// far-away zones: the chart shows only what the current decision
// needs, and the price domain is cropped to these bands (PriceChart).
// ---------------------------------------------------------------------------
type ZoneSetLike = { supportZones: ZT["supportZones"]; resistanceZones: ZT["resistanceZones"]; insideZone: ZT["insideZone"] };

function zoneSetForTf(zt: ZT, tf: TF): ZoneSetLike {
  if (tf === "1w" && zt.weeklyZones) return zt.weeklyZones;
  if (tf === "1mo" && zt.monthlyZones) return zt.monthlyZones;
  return zt;
}

function zoneRangeLabel(z: { lo: number; hi: number }): string {
  return z.hi > z.lo ? `$${fmt(z.lo)}–${fmt(z.hi)}` : `$${fmt(z.lo)}`;
}
// A visit is any time price entered the band, including straight through
// it, so "tested" claimed more than the count knows (2026-12-30).
function zoneTouchLabel(z: { touches: number }): string {
  return `visited ${z.touches} time${z.touches === 1 ? "" : "s"}`;
}

// A band wider than half its own low edge is not a floor or a ceiling. The
// width follows today's monthly or weekly swing, so prices from years ago
// merged into one block (2026-12-30: MU "$0.34–65.67 price floor", NVDA
// "$0.06–11.57"; 51 of 123 names carried one on the monthly chart).
const usableZone = (z: { lo: number; hi: number }) => z.lo > 0 && z.hi <= 1.5 * z.lo;

function drawnZoneBands(zt: ZT, tf: TF): ZoneBandDraw[] {
  const stored = zoneSetForTf(zt, tf);
  const set = {
    resistanceZones: stored.resistanceZones.filter(usableZone),
    supportZones: stored.supportZones.filter(usableZone),
    insideZone: stored.insideZone && usableZone(stored.insideZone) ? stored.insideZone : null,
  };
  const close = zt.lastClose;
  const bands: ZoneBandDraw[] = [];
  // A close newer than the zones file can have moved into a zone or out
  // of the one it was in: place every zone by that close, so none
  // vanishes or keeps saying the close is inside it.
  const holds = (z: { lo: number; hi: number }) => z.lo <= close && close <= z.hi;
  const inside = [set.insideZone, ...set.resistanceZones, ...set.supportZones].find((z) => z != null && holds(z)) ?? null;
  const left = set.insideZone && !holds(set.insideZone) ? [set.insideZone] : [];
  const res = [...set.resistanceZones, ...left]
    .filter((z) => z.lo > close)
    .sort((a, b) => a.lo - b.lo)
    .slice(0, 2);
  const sup = [...set.supportZones, ...left]
    .filter((z) => z.hi < close)
    .sort((a, b) => b.hi - a.hi)
    .slice(0, 2);
  for (const z of res) bands.push({ kind: "resistance", lo: z.lo, hi: z.hi, label: `${zoneRangeLabel(z)} price ceiling · ${zoneTouchLabel(z)}` });
  // Congestion-support gap (2026-12-17, downsideReferences in
  // compose/zones): on the daily set (the 15m chart draws it too)
  // when the first daily support sits >10% below the close, the
  // nearer downside levels draw as labelled lines FIRST and the far
  // zone is labelled the deeper floor — never the only/first
  // downside on the chart. Weekly/monthly views keep their own
  // zones (the weekly inside band already shows the congestion).
  const downside = tf === "1d" ? downsideReferences(zt) : null;
  if (downside) {
    downside.near.forEach((v, i) => {
      bands.push({ kind: "support", lo: v, hi: v, label: i === 0 ? `First downside $${fmt(v)}` : `Downside $${fmt(v)}` });
    });
  }
  for (const z of sup) {
    const isDeeper = downside != null && z.lo === downside.deeper.lo && z.hi === downside.deeper.hi;
    bands.push({
      kind: "support",
      lo: z.lo,
      hi: z.hi,
      label: `${zoneRangeLabel(z)} ${isDeeper ? "deeper floor" : "price floor"} · ${zoneTouchLabel(z)}`,
    });
  }
  if (inside) {
    bands.push({ kind: "inside", lo: inside.lo, hi: inside.hi, label: `${zoneRangeLabel(inside)} · last close is inside · ${zoneTouchLabel(inside)}` });
  }
  return bands;
}

// Recorded sell targets (2026-12-06): the zones file's per-ticker
// `targets` list — Ani's own recorded targets only (IREN's $21 first
// sell target; every other name's list is empty), never derived from
// market data. Each draws as a labelled dotted line at its price,
// merged into the same bands array the charts and legend consume, so
// it joins the decision-cropped domain like a zone. The first
// recorded target carries the "First sell target" name, matching the
// nightly chart; any later ones are plain "Sell target".
function targetLabel(price: number, index: number): string {
  return index === 0 ? `First sell target $${fmt(price)}` : `Sell target $${fmt(price)}`;
}
function drawnTargetLines(zt: ZT): ZoneBandDraw[] {
  return zt.targets.map((t, i) => ({ kind: "target" as const, lo: t, hi: t, label: targetLabel(t, i) }));
}

// The nearest decision edges around the close, for the distance strip
// and the closing-window banner: the nearest support zone below and
// resistance zone above (daily zones — decisions run off daily
// closes), plus the zone the close sits inside when there is one.
function decisionEdges(zt: ZT): {
  below: { range: string; lo: number; hi: number } | null;
  above: { range: string; lo: number; hi: number } | null;
  inside: { range: string; lo: number; hi: number } | null;
} {
  const close = zt.lastClose;
  const below = zt.supportZones
    .filter((z) => z.hi < close)
    .sort((a, b) => b.hi - a.hi)[0];
  const above = zt.resistanceZones
    .filter((z) => z.lo > close)
    .sort((a, b) => a.lo - b.lo)[0];
  return {
    below: below ? { range: zoneRangeLabel(below), lo: below.lo, hi: below.hi } : null,
    above: above ? { range: zoneRangeLabel(above), lo: above.lo, hi: above.hi } : null,
    inside: zt.insideZone ? { range: zoneRangeLabel(zt.insideZone), lo: zt.insideZone.lo, hi: zt.insideZone.hi } : null,
  };
}

// Nudge a label's y at least 16px from every price-label y (close /
// live tag), staying inside the plot — zone labels must
// never print over the price label.
function avoidPriceLabels(labelY: number, priceYs: number[], top: number, bottom: number): number {
  let y = labelY;
  for (const py of priceYs) {
    if (Math.abs(y - py) < 16) y = py - 16 >= top + 10 ? py - 16 : py + 16;
  }
  return Math.max(top + 10, Math.min(bottom - 3, y));
}

function ZonesBandsLayer(rawProps: unknown) {
  const props = rawProps as LayerScaleProps & {
    bands?: ZoneBandDraw[];
    avoidPrices?: (number | null | undefined)[];
    firstDate?: string;
    lastDate?: string;
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.bands || !props.domain) return null;
  // A zone is a PRICE band with no time extent: it spans the plot
  // rectangle exactly, at any window — the pre-fix span ran from the
  // first visible category to the last, so any mismatch between the
  // React window state and the scale's displayed categories shrank
  // or killed the band mid-gesture.
  const rect = plotRectOf(props, xScale, yScale, props.firstDate, props.lastDate);
  if (!rect) return null;
  const [dLo, dHi] = props.domain;
  type Item = { b: ZoneBandDraw; color: string; isLine: boolean; yTop: number; yBot: number; labelY: number };
  const items: Item[] = [];
  for (const b of props.bands) {
    if (b.hi < dLo || b.lo > dHi) continue;
    // Horizontal band: intersecting its y-range with the plot
    // rect IS the correct clip (the band is level, so this
    // preserves its edges exactly at any domain). A single-price
    // zone (hi == lo — e.g. a 1-touch swing extreme) draws as the
    // nightly chart draws it: a dotted line at the price, not a
    // sliver of a band.
    const yTop = Math.max(rect.top, Math.min(rect.bottom, yScale(b.hi)));
    const yBot = Math.max(rect.top, Math.min(rect.bottom, yScale(b.lo)));
    items.push({
      b,
      color: b.kind === "resistance" ? DOWN : b.kind === "support" ? UP : AMBER,
      isLine: b.hi <= b.lo,
      yTop,
      yBot,
      labelY: 0,
    });
  }
  // Labels: a band's sits at its top edge, a line's just above it;
  // nudged apart (min 11px) so two close zones stay readable.
  items.sort((a, b) => a.yTop - b.yTop);
  const separate = () => {
    let lastLabelY = -Infinity;
    for (const it of items) {
      it.labelY = Math.min(rect.bottom - 3, Math.max(rect.top + 10, it.labelY, lastLabelY + 14));
      lastLabelY = it.labelY;
    }
    for (let i = items.length - 2; i >= 0; i--) {
      items[i]!.labelY = Math.max(rect.top + 10, Math.min(items[i]!.labelY, items[i + 1]!.labelY - 14));
    }
  };
  for (const it of items) it.labelY = it.isLine ? it.yTop - 4 : it.yTop + 12;
  separate();
  const priceYs = (props.avoidPrices ?? []).filter((v): v is number => v != null && v >= dLo && v <= dHi).map((v) => yScale(v));
  for (const it of items) it.labelY = avoidPriceLabels(it.labelY, priceYs, rect.top, rect.bottom);
  separate(); // price avoidance must not re-collide zone labels
  return (
    <g>
      {items.map((it, i) => (
        <g key={i}>
          {it.isLine ? (
            <line x1={rect.left} y1={it.yTop} x2={rect.right} y2={it.yTop} stroke={it.color} strokeWidth={1.2} strokeDasharray="2 3" strokeOpacity={0.85} />
          ) : (
            <rect x={rect.left} y={it.yTop} width={Math.max(0, rect.right - rect.left)} height={Math.max(2, it.yBot - it.yTop)} fill={it.color} fillOpacity={0.13} />
          )}
          <text x={rect.left + 6} y={it.labelY} fontSize={9.5} fontWeight={600} fill={it.color} stroke="var(--bg)" strokeWidth={3} style={{ paintOrder: "stroke" }}>
            {it.b.label}
          </text>
        </g>
      ))}
    </g>
  );
}

// ---------------------------------------------------------------------------
// Press-and-hold scrub (TradingView-style), shared by both charts. A
// press held ~280ms without moving engages it (a drag that moves first
// pans instead — see each chart's gesture state machine): a crosshair
// snapped to the nearest bar, the finger's price as a tag ON the price
// axis, and the bar's date as a tag on the time axis. Price + date
// ONLY — per Ani's 2026-11-08 rule there is no floating readout box
// and no EMA values are ever displayed.
// ---------------------------------------------------------------------------
// The scrub state is DATA coordinates — the bar's key and the PRICE
// under the finger (converted from pixels at gesture time, through
// the domain in effect then). The pre-fix state stored a pixel y
// offset, which silently became a different price the moment the
// domain or the plot height changed under it.
type ScrubState = { key: string; label: string; price: number };

function ScrubLayer(rawProps: unknown) {
  const props = rawProps as LayerScaleProps & {
    scrub?: ScrubState | null;
    firstKey?: string;
    lastKey?: string;
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.scrub || !props.domain) return null;
  const rect = plotRectOf(props, xScale, yScale, props.firstKey, props.lastKey);
  if (!rect) return null;
  const bw = xScale.bandwidth ? xScale.bandwidth() : 7;
  const x = xScale(props.scrub.key);
  if (x == null) return null;
  const cx = x + bw / 2;
  // The stored price is projected through THIS render's scale, so
  // the crosshair sits at the same price under any transform; only
  // the drawing is kept inside the plot rect.
  const y = Math.max(rect.top, Math.min(rect.bottom, yScale(props.scrub.price)));
  const priceText = props.scrub.price.toFixed(2);
  const chipW = props.scrub.label.length * 6.4 + 12;
  const chipX = Math.max(rect.left, Math.min(rect.right - chipW, cx - chipW / 2));
  return (
    <g style={{ pointerEvents: "none" }}>
      <line x1={cx} y1={rect.top} x2={cx} y2={rect.bottom} stroke="var(--dim)" strokeWidth={1} strokeDasharray="4 3" />
      <line x1={rect.left} y1={y} x2={rect.right} y2={y} stroke={AMBER} strokeWidth={1} strokeDasharray="4 3" />
      <circle cx={cx} cy={y} r={3.5} fill={AMBER} stroke="var(--bg)" strokeWidth={1.5} />
      <rect x={rect.right + 2} y={y - 8.5} width={44} height={17} rx={3} fill={AMBER} />
      <text x={rect.right + 24} y={y + 3.5} textAnchor="middle" fontSize={10.5} fontWeight={700} fill="#000">
        {priceText}
      </text>
      <rect x={chipX} y={rect.bottom + 3} width={chipW} height={15} rx={3} fill={AMBER} />
      <text x={chipX + chipW / 2} y={rect.bottom + 14} textAnchor="middle" fontSize={9.5} fontWeight={700} fill="#000">
        {props.scrub.label}
      </text>
    </g>
  );
}

// ---------------------------------------------------------------------------
// Latest-close marker — the nightly chart standard: a dot on the last
// bar's close with a "$X (±Y%)" label (price only — no "Close"
// wording, per the 2026-12-06 one-price rule), so the price every
// decision runs off is marked ON the chart itself. Data coordinates
// only, like every layer: it re-projects through the current scales
// on every render and skips when the close sits outside the domain.
// ---------------------------------------------------------------------------
function CloseMarkerLayer(rawProps: unknown) {
  const props = rawProps as LayerScaleProps & {
    closeInfo?: { key: string; close: number; prevClose: number | null } | null;
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.closeInfo || !props.domain) return null;
  const { key, close, prevClose } = props.closeInfo;
  const [dLo, dHi] = props.domain;
  if (close < dLo || close > dHi) return null;
  const bw = xScale.bandwidth ? xScale.bandwidth() : 7;
  const x = xScale(key);
  if (x == null) return null;
  const cx = x + bw / 2;
  const cy = yScale(close);
  const chg = prevClose != null && prevClose > 0 ? ((close - prevClose) / prevClose) * 100 : null;
  const label = `$${fmt(close)}${chg != null ? ` (${chg >= 0 ? "+" : ""}${chg.toFixed(1)}%)` : ""}`;
  return (
    <g style={{ pointerEvents: "none" }}>
      <circle cx={cx} cy={cy} r={3.5} fill="var(--text)" stroke="var(--bg)" strokeWidth={1.5} />
      <text x={cx - 8} y={cy + 3.5} textAnchor="end" fontSize={10} fontWeight={700} fill="var(--text)" stroke="var(--bg)" strokeWidth={3.5} style={{ paintOrder: "stroke" }}>
        {label}
      </text>
    </g>
  );
}

// ---------------------------------------------------------------------------
// Live price line (Ani, 2026-12-06; calmed 2026-12-07) — a thin
// dashed pink horizontal at the price the name is trading at NOW,
// on every chart. Deliberately quieter than the candles and EMA
// lines (1px, dashed, ~half opacity, an outlined tag instead of a
// solid fill): the solid full-weight original overwhelmed the
// chart. Labelled with the price ONLY — no session wording, ever.
// Data coordinates like every layer: it re-projects through the
// current scale on every render, spans the plot rect, and skips
// when the price sits outside the domain. It is a display line
// only — decisions, triggers and zones still run off the close.
// ---------------------------------------------------------------------------
function LivePriceLayer(rawProps: unknown) {
  const props = rawProps as LayerScaleProps & {
    live?: LiveLine | null;
    firstKey?: string;
    lastKey?: string;
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.live || !props.domain) return null;
  const [dLo, dHi] = props.domain;
  if (props.live.price < dLo || props.live.price > dHi) return null;
  const rect = plotRectOf(props, xScale, yScale, props.firstKey, props.lastKey);
  if (!rect) return null;
  const y = yScale(props.live.price);
  const label = `$${fmt(props.live.price)}`;
  const tagW = label.length * 6.2 + 10;
  const tagX = Math.max(rect.left, rect.right - tagW);
  const tagY = Math.max(rect.top, Math.min(rect.bottom - 15, y - 17));
  return (
    <g style={{ pointerEvents: "none" }}>
      <line x1={rect.left} y1={y} x2={rect.right} y2={y} stroke={LIVEC} strokeWidth={1} strokeDasharray="5 4" strokeOpacity={props.live.stale ? 0.3 : 0.55} />
      <rect x={tagX} y={tagY} width={tagW} height={15} rx={3} fill="var(--bg)" fillOpacity={0.88} stroke={props.live.stale ? "#5c6670" : LIVEC} strokeWidth={0.75} strokeOpacity={props.live.stale ? 0.6 : 0.8} />
      <text x={tagX + tagW / 2} y={tagY + 11} textAnchor="middle" fontSize={9.5} fontWeight={600} fill={props.live.stale ? "#93a1b0" : LIVEC}>
        {label}
      </text>
    </g>
  );
}

// ---------------------------------------------------------------------------
// Swing pivots — HH / HL / LH / LL labels on every PriceChart (daily,
// weekly and monthly, every ticker). Computed in the browser from the
// bars already served for that timeframe — no new payload, no server
// change — so each timeframe shows ITS OWN swing structure (a weekly
// HH is a weekly swing high, not a daily one relabelled).
// Method: a fractal swing — a bar whose high is strictly the highest
// high (or whose low is strictly the lowest low) across a window of
// W bars on EACH side. Daily uses W=5, the same fractal width the
// server's zones/trendlines method uses on daily bars; weekly and
// monthly use W=3 (far fewer bars per series — a 5-bar window on ~70
// monthly bars would leave almost no readable structure).
// CONFIRMED ONLY, never repainted: a pivot at index i is emitted only
// when i + W < bars.length, i.e. the full right-hand side of its
// window already exists in the served bars. The most recent W bars
// of every series therefore NEVER carry a pivot label — the latest
// swing is unconfirmed until price has moved away from it — and a
// label, once shown, can never move or change as new bars arrive
// (its window is complete and frozen).
// Labels are relational, computed over the FULL series (not just the
// visible window, so panning never relabels the first visible pivot):
// each high is HH above the previous pivot high, LH below it (first
// high: H); each low is HL above the previous pivot low, LL below it
// (first low: L); an exactly-equal repeat keeps the plain H / L.
// Colour follows direction: HH / HL green, LH / LL red, first H / L
// neutral — a run of green HH + HL reads as an uptrend, red LH + LL
// as a downtrend, at a glance. Small dot at the pivot's own bar and
// price; label just outside it. No tooltip, no readout box.
// ---------------------------------------------------------------------------
type SwingPivot = { date: string; kind: "high" | "low"; price: number; label: "H↑" | "H↓" | "H" | "L↑" | "L↓" | "L" };

const PIVOT_WINDOW: Record<TF, number> = { "15m": 5, "1d": 5, "1w": 3, "1mo": 3 };

function computeSwingPivots(bars: ChartBar[], tf: TF): SwingPivot[] {
  const W = PIVOT_WINDOW[tf] ?? 5;
  const pivots: SwingPivot[] = [];
  let prevHigh: number | null = null;
  let prevLow: number | null = null;
  // i stops at bars.length - 1 - W: the pivot's right-hand window
  // must be fully present in the served bars (confirmed swing only).
  for (let i = W; i <= bars.length - 1 - W; i++) {
    const bar = bars[i];
    if (!bar) continue;
    const h = bar.high;
    if (h != null) {
      let isHigh = true;
      for (let j = i - W; j <= i + W; j++) {
        if (j === i) continue;
        const bh = bars[j]?.high;
        if (bh != null && bh >= h) {
          isHigh = false;
          break;
        }
      }
      if (isHigh) {
        const label: SwingPivot["label"] = prevHigh == null || h === prevHigh ? "H" : h > prevHigh ? "H↑" : "H↓";
        pivots.push({ date: bar.date, kind: "high", price: h, label });
        prevHigh = h;
      }
    }
    const l = bar.low;
    if (l != null) {
      let isLow = true;
      for (let j = i - W; j <= i + W; j++) {
        if (j === i) continue;
        const bl = bars[j]?.low;
        if (bl != null && bl <= l) {
          isLow = false;
          break;
        }
      }
      if (isLow) {
        const label: SwingPivot["label"] = prevLow == null || l === prevLow ? "L" : l > prevLow ? "L↑" : "L↓";
        pivots.push({ date: bar.date, kind: "low", price: l, label });
        prevLow = l;
      }
    }
  }
  return pivots;
}

function pivotColor(label: SwingPivot["label"]): string {
  if (label === "H↑" || label === "L↑") return UP;
  if (label === "H↓" || label === "L↓") return DOWN;
  return "var(--dim)";
}

function PivotLabelsLayer(rawProps: unknown) {
  const props = rawProps as {
    xAxisMap?: Record<string, { scale: ((v: string) => number | undefined) & { bandwidth?: () => number } }>;
    yAxisMap?: Record<string, { scale: (v: number) => number }>;
    pivots?: SwingPivot[];
    domain?: [number, number];
  };
  const xScale = props.xAxisMap ? Object.values(props.xAxisMap)[0]?.scale : undefined;
  const yScale = props.yAxisMap ? Object.values(props.yAxisMap)[0]?.scale : undefined;
  if (!xScale || !yScale || !props.pivots || !props.domain) return null;
  const bw = xScale.bandwidth ? xScale.bandwidth() : 7;
  const [dLo, dHi] = props.domain;
  const yTop = yScale(dHi);
  const yBot = yScale(dLo);
  return (
    <g>
      {props.pivots.map((p, i) => {
        const x = xScale(p.date);
        if (x == null) return null;
        // A pivot whose price is outside the current domain is off
        // the plot together with its candle: dot and label skip as
        // one. The pre-fix code drew the dot at the extrapolated
        // (off-plot) position while clamping only the label inside,
        // so an axis rescale tore the pair apart.
        if (p.price < dLo || p.price > dHi) return null;
        const cx = x + bw / 2;
        const y = yScale(p.price);
        const color = pivotColor(p.label);
        const rawLabelY = p.kind === "high" ? y - 7 : y + 13;
        const labelY = Math.max(yTop + 9, Math.min(yBot - 3, rawLabelY));
        return (
          <g key={`${p.date}-${p.kind}-${i}`}>
            <circle cx={cx} cy={y} r={2.4} fill={color} stroke="var(--bg)" strokeWidth={1} />
            <text
              x={cx}
              y={labelY}
              textAnchor="middle"
              fontSize={8.5}
              fontWeight={700}
              fill={color}
              stroke="var(--bg)"
              strokeWidth={3}
              style={{ paintOrder: "stroke" }}
            >
              {p.label}
            </text>
          </g>
        );
      })}
    </g>
  );
}

// ---------------------------------------------------------------------------
// Chart window in EXTENDED index space — shared by PriceChart and
// IntradayChart. The series the chart draws is the real bars plus a
// tail of empty FUTURE slots (half the series again, appended as
// null-OHLC categories), and the visible window [start, end] indexes
// that extended series: end may run past the last real bar, which is
// exactly the TradingView future whitespace Ani asked for ("move it
// beyond the current time by pushing it to the left"). The clamp
// keeps at most HALF the visible window in the future (future slots
// visible ≤ real bars visible), so the series can never be pushed
// off-screen, and the count stays within [8, series + future tail].
// ---------------------------------------------------------------------------
function clampChartWindow(len: number, future: number, s: number, e: number): { start: number; end: number } {
  const total = len + future;
  if (len <= 0 || total <= 0) return { start: 0, end: 0 };
  const count = Math.max(Math.min(8, total), Math.min(total, e - s + 1));
  let ns = s;
  let ne = ns + count - 1;
  const maxEnd = Math.min(len - 1 + Math.floor(count / 2), total - 1);
  if (ne > maxEnd) {
    ne = maxEnd;
    ns = ne - count + 1;
  }
  if (ns < 0) {
    ns = 0;
    ne = count - 1;
  }
  return { start: ns, end: ne };
}

// Future slot dates for the daily-family chart, stepping forward on
// the timeframe's own cadence from the last real bar: trading days
// (weekends and holidays skipped) for daily, +7d weekly, +1 month monthly, so
// the future whitespace sits on the timeframe's own time axis.
function futureBarDates(lastDate: string, tf: TF, count: number): string[] {
  const out: string[] = [];
  const d = new Date(`${lastDate}T12:00:00Z`);
  for (let i = 0; i < count; i++) {
    if (tf === "1w") d.setUTCDate(d.getUTCDate() + 7);
    else if (tf === "1mo") {
      d.setUTCDate(1);
      d.setUTCMonth(d.getUTCMonth() + 1);
    } else {
      do {
        d.setUTCDate(d.getUTCDate() + 1);
      } while (!isNyseSession(d.toISOString().slice(0, 10)));
    }
    out.push(d.toISOString().slice(0, 10));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Full price chart — TradingView-style usability: price scale right, time
// scale bottom, range presets plus a
// brush strip to zoom and pan back through the full history. What draws
// is fixed to the current decision (2026-12-06 declutter, the rebuilt
// nightly chart standard): candles, the 21 EMA only (weekly adds the
// 200W EMA200 where it honestly exists), the nearest two support +
// two resistance zones from the zones file labelled with range +
// touches, confirmed swing pivots, grade markers,
// and the latest close marked. The default window is the recent ~60
// sessions and the price domain is cropped to the drawn zones — no
// saved level lines, no calculated pivots, no full-history axis crush.
// Rendered fresh (via `key`) for each ticker + timeframe so the window
// state resets cleanly.
// ---------------------------------------------------------------------------
const RANGE_PRESETS: Record<TF, { label: string; count: number | null }[]> = {
  // The 15-minute view has its own chart component with its own session
  // presets; PriceChart never renders it, so this entry only completes
  // the record.
  "15m": [{ label: "All", count: null }],
  "1d": [
    { label: "1M", count: 22 },
    { label: "3M", count: 60 },
    { label: "6M", count: 132 },
    { label: "1Y", count: 252 },
  ],
  "1w": [
    { label: "6M", count: 26 },
    { label: "1Y", count: 52 },
    { label: "3Y", count: 156 },
    { label: "All", count: null },
  ],
  "1mo": [
    { label: "1Y", count: 12 },
    { label: "3Y", count: 36 },
    { label: "All", count: null },
  ],
};
// Monthly opens on everything it has: grades begin in October 2022, and a
// three-year window left their first year out of sight.
const DEFAULT_COUNT: Record<TF, number | null> = { "15m": null, "1d": 60, "1w": 52, "1mo": null };

function PriceChart({
  bars,
  gradeMarkers,
  gradeSteps,
  grades,
  zonesTrendlines,
  live,
  tf,
  ticker,
  onGradeTap,
}: {
  bars: ChartBar[];
  gradeMarkers: PlacedMarker[]; // the paper test's arrows
  gradeSteps: BarSteps<GradeMarker>[]; // new grades, bar by bar on this timeframe
  grades: GradeMarker[]; // the same new grades by date, oldest first
  zonesTrendlines: ZT | null;
  live?: LiveLine | null;
  tf: TF;
  ticker: string;
  onGradeTap: (m: PlacedMarker) => void;
}) {
  const len = bars.length;
  const chartWrapRef = useRef<HTMLDivElement | null>(null);
  const plotWidth = usePlotWidth(chartWrapRef, true);
  // The weekly 200 EMA line exists only on the weekly view and only
  // when the server could compute it (≥200 weekly bars — every value
  // is null otherwise, so no line and no legend entry appear).
  const hasEma200 = tf === "1w" && bars.some((b) => b.ema200 != null);
  const defCount = DEFAULT_COUNT[tf];
  // Default window ALWAYS the preset (Daily 3M) — an anchored
  // pre-series sleeve entry must not force full-history open
  // (2026-12-13: SNDK opened on years, recent candles crushed).
  const defStart = defCount == null ? 0 : Math.max(0, len - defCount);
  const [win, setWin] = useState<{ start: number; end: number }>({ start: defStart, end: Math.max(0, len - 1) });
  const [scrub, setScrub] = useState<ScrubState | null>(null);
  // Manual price scale (TradingView-style): set by a vertical drag on
  // the right-hand price axis, cleared by a double-tap / double-click
  // on the axis. While set it REPLACES the auto-fit domain and stays
  // put through pans and zooms; null = auto-fit the visible bars.
  const [yDomain, setYDomain] = useState<[number, number] | null>(null);
  const start = Math.min(win.start, Math.max(0, len - 1));
  // `end` indexes the EXTENDED series (real bars + future slots) and
  // may run past the last real bar — that overshoot IS the future
  // whitespace. `endReal` is the same window clamped to real bars,
  // for everything that reads bar values (domain, markers, dates).
  const end = win.end;
  const endReal = Math.min(win.end, Math.max(0, len - 1));
  const firstDate = bars[start]?.date ?? "";
  const lastDate = bars[endReal]?.date ?? "";
  // Future slots: empty categories past the last bar (half the series
  // again — the window clamp never lets more than half the WINDOW be
  // future, so this tail always covers the reachable overshoot).
  // Their dates step forward on the timeframe's own cadence so the
  // time axis reads correctly across the gap.
  // Future whitespace capped ~10% of the default window (2026-12-13:
  // half-series tail projected x-axis to 2026-06, 35% empty).
  const futureCount = Math.max(4, Math.ceil((defCount ?? 60) * 0.12));
  const futureDates = useMemo(() => {
    const last = bars[bars.length - 1];
    return last && futureCount > 0 ? futureBarDates(last.date, tf, futureCount) : [];
  }, [bars, tf, futureCount]);

  // The drawn zone bands for this timeframe (nightly standard: the
  // nearest two supports + two resistances around the close, plus a
  // zone the close sits inside) — computed before the domain because
  // the domain is cropped to them.
  const bands = useMemo(
    () => (zonesTrendlines ? [...drawnZoneBands(zonesTrendlines, tf), ...drawnTargetLines(zonesTrendlines)] : []),
    [zonesTrendlines, tf],
  );

  const { domain: autoDomain, data } = useMemo(() => {
    const enriched = bars.map((b) => ({
      ...b,
      range: [b.low ?? b.close ?? 0, b.high ?? b.close ?? 0] as [number, number],
    }));
    // Future slots ride along as null-OHLC categories: candles, the
    // EMA line, pivots and markers draw nothing there, while zones
    // extend across them.
    for (const fd of futureDates) {
      enriched.push({
        date: fd,
        open: null,
        high: null,
        low: null,
        close: null,
        volume: null,
        ema9: null,
        ema21: null,
        ema50: null,
        ema200: null,
        range: [0, 0] as [number, number],
      });
    }
    // Y-domain: visible-window decision frame (compose/chart.ts) —
    // Daily anchors on the last 20 visible candles + near zones, so
    // an old spike inside the 3M window cannot crush recent candles;
    // weekly/monthly fit their whole visible window. Far zones and
    // full-history extremes never move the axis.
    const visibleBars = bars.slice(start, endReal + 1);
    return {
      domain: chartDomain({
        bars: visibleBars,
        bands,
        livePrice: live?.price ?? null,
        anchorLast: tf === "1d" ? 20 : null,
      }),
      data: enriched,
    };
  }, [bars, start, endReal, bands, futureDates, live, tf]);

  // Effective price domain: the manual axis scale while one is in
  // effect, else the auto-fit. The YAxis and every Customized layer
  // receive THIS, so the drawn axis and every drawn line always agree.
  // Under auto-fit the chips get room of their own below the candles.
  const chipLayout = useMemo(() => layoutGradeChips(gradeSteps, data.slice(start, end + 1).map((d) => d.date), plotWidth), [gradeSteps, data, start, end, plotWidth]);
  const domain = yDomain ?? withChipRoom(autoDomain, chipLayout, PLOT_HEIGHT);
  // The last VISIBLE category — a future slot's date when the window
  // runs past the last bar — the right edge the horizontal layers
  // (zones, levels, scrub line) span to.
  const lastKey = data[end]?.date ?? lastDate;


  const byDate = useMemo(() => new Map(bars.map((b) => [b.date, b])), [bars]);
  // Every marker — including the anchored pre-series entry, whose
  // barDate is the first bar of the series — is placed by its barDate
  // and filtered by the visible window exactly the same way, so a
  // pan/zoom only changes which markers are in view, never where a
  // marker sits relative to its bar.
  const visibleGradeMarkers: PlacedMarker[] = useMemo(
    () => gradeMarkers.filter((m) => m.barDate >= firstDate && m.barDate <= lastDate),
    [gradeMarkers, firstDate, lastDate],
  );

  // Swing pivots for THIS timeframe's bars: computed over the full
  // series (so each label's HH/LH/HL/LL relation is to the previous
  // pivot in the whole history, never just the visible window), then
  // filtered to the visible window exactly like the grade markers —
  // pan/zoom changes which pivots are in view, never their labels.
  const allPivots = useMemo(() => computeSwingPivots(bars, tf), [bars, tf]);
  const visiblePivots: SwingPivot[] = useMemo(
    () => allPivots.filter((p) => p.date >= firstDate && p.date <= lastDate),
    [allPivots, firstDate, lastDate],
  );

  // The latest close marker draws only while the last real bar is in
  // the visible window (panned back into history it scrolls off with
  // its bar, like every marker).
  const lastBar = bars[bars.length - 1];
  const prevBar = bars[bars.length - 2];
  const closeInfo =
    endReal === Math.max(0, len - 1) && lastBar?.close != null
      ? { key: lastBar.date, close: lastBar.close, prevClose: prevBar?.close ?? null }
      : null;
  const tickFmt = tf === "1w" ? weekTick : tf === "1mo" ? monthTick : (d: string) => d.slice(5);
  const activePreset = RANGE_PRESETS[tf].findIndex((p) => (p.count == null ? start === 0 : start === Math.max(0, len - p.count)) && end === len - 1);

  // --- TradingView-style gestures --------------------------------------
  // Pinch (two fingers) zooms around the pinch centre; a one-finger drag
  // pans through history — including INTO THE FUTURE: the window may
  // run past the last bar (up to half the window of empty space, see
  // clampChartWindow), leaving the series pushed left with whitespace
  // at the right; a press-and-hold scrubs (crosshair + price tag
  // on the axis + date tag — see ScrubLayer); the mouse wheel zooms at
  // the cursor and a mouse drag pans. A vertical drag that STARTS on
  // the right-hand price axis scales the price range instead (manual
  // yDomain — drag down expands the visible range, drag up compresses
  // it), and a double-tap / double-click on the axis resets it to
  // auto-fit. Every gesture drives the SAME `win` window the
  // range presets and the brush strip control, so presets, brush,
  // markers and the Y domain stay in sync — a gesture only
  // changes which part of history is visible, never which markers or
  // signals exist. Gesture scheme for brush vs pan: a gesture that
  // STARTS on the brush strip (travellers / slide) is left to Recharts'
  // Brush; gestures starting on the plot area belong to pan/pinch. The
  // wrapper carries touch-action:none, so a gesture that starts on the
  // chart is captured by the chart — the page never scrolls or zooms
  // under it — while the rest of the page scrolls normally. A click
  // that trails a real drag/pinch is swallowed (timestamped window) so
  // panning across a marker never opens its tap panel by accident; a
  // plain tap still does.
  const winRef = useRef(win);
  winRef.current = win;
  const lenRef = useRef(len);
  lenRef.current = len;
  const barsRef = useRef(bars);
  barsRef.current = bars;
  const domainRef = useRef(domain);
  domainRef.current = domain;
  const autoDomainRef = useRef(autoDomain);
  autoDomainRef.current = autoDomain;
  const futureRef = useRef(futureCount);
  futureRef.current = futureCount;
  const lastAxisTapRef = useRef(0);
  const suppressClickUntilRef = useRef(0);
  useEffect(() => {
    const el = chartWrapRef.current;
    if (!el) return;
    const clampWin = (s: number, e: number): { start: number; end: number } => clampChartWindow(lenRef.current, futureRef.current, s, e);
    // Plot width excludes the right-hand price axis (46px) + chart margins.
    const plotWidth = () => Math.max(120, el.clientWidth - 50);
    const fracX = (clientX: number) => {
      const r = el.getBoundingClientRect();
      return Math.max(0, Math.min(1, (clientX - r.left) / plotWidth()));
    };
    const zoomAt = (frac: number, newCount: number, base: { start: number; end: number }) => {
      const count0 = base.end - base.start + 1;
      const anchor = base.start + frac * (count0 - 1);
      const ns = Math.round(anchor - frac * (newCount - 1));
      setWin(clampWin(ns, ns + newCount - 1));
    };
    const panBy = (dxPx: number, base: { start: number; end: number }) => {
      const count0 = base.end - base.start + 1;
      // Content follows the finger/cursor: dragging right reveals older bars.
      const shift = -Math.round((dxPx / plotWidth()) * count0);
      if (shift !== 0) setWin(clampWin(base.start + shift, base.end + shift));
    };
    const inBrush = (t: EventTarget | null) => t instanceof Element && t.closest(".recharts-brush") != null;

    // Price-axis scaling (TradingView-style): a press that starts on
    // the right-hand axis strip — 64px, the 46px axis plus a finger's
    // width of grace past the plot edge the plot width excludes —
    // drags the PRICE scale instead of panning. Drag down expands the
    // visible price range, drag up compresses it, exponential in the
    // drag distance and anchored on the price under the finger (that
    // price keeps its place in the domain while the range around it
    // grows or shrinks). The result is the manual yDomain, which pans
    // and zooms never touch; a double-tap (touch) or double-click
    // (mouse) on the axis clears it back to auto-fit.
    const inAxis = (clientX: number) => clientX - el.getBoundingClientRect().left > el.clientWidth - 64;
    // The wider right-side zone: a gesture starting here is not
    // necessarily ON the axis — a real finger is 40–60px wide, so
    // its reported centre sits well left of the labels it covers —
    // so a gesture that starts in this zone is classified by its
    // DIRECTION once it moves: vertical-dominant becomes an axis
    // scale, horizontal-dominant a pan. Before this, a vertical
    // drag starting even a few px left of the axis strip was
    // classified as a pan, and pans ignore vertical movement, so
    // the price scale never moved — the reported "finger on the
    // right side doesn't scale" bug (reproduced by dispatching
    // real touch drags at several distances from the right edge:
    // inside the strip scaled, 70px and 110px out did nothing).
    const nearAxis = (clientX: number) => clientX - el.getBoundingClientRect().left > el.clientWidth - 120;
    type AxisDrag = { startY: number; base: [number, number]; anchor: number; frac: number; moved: boolean; dead: boolean };
    // The plot's vertical extent in client coordinates, measured off
    // elements whose edges ARE the plot edges: the top is the chart's
    // top margin (8px — the ComposedChart margin prop) below the
    // wrapper's top, and the bottom is the top edge of the rendered
    // XAxis group, whose axis line sits exactly on the plot's bottom
    // edge. NEVER measure against the CartesianGrid group's bounding
    // box (the pre-fix code did): that box spans only the outermost
    // TICK lines, which sit inside the plot by an amount that changes
    // every time the domain — and so the tick set — changes. An anchor
    // measured against it was never the price under the finger, and
    // every new drag re-pinned the domain somewhere else, so the
    // chart walked further off with each stroke the longer you
    // dragged (the reported bug).
    const plotTop = () => el.getBoundingClientRect().top + 8;
    const plotHeight = () => {
      const xa = el.querySelector(".recharts-xAxis");
      const bottom = xa ? xa.getBoundingClientRect().top : el.getBoundingClientRect().bottom - 56;
      return Math.max(1, bottom - plotTop());
    };
    const axisDragAt = (startY: number, dom: [number, number], dead: boolean): AxisDrag => {
      const frac = Math.max(0, Math.min(1, (startY - plotTop()) / plotHeight()));
      return { startY, base: dom, anchor: dom[1] - frac * (dom[1] - dom[0]), frac, moved: false, dead };
    };
    const startAxisDrag = (clientY: number, dead: boolean): AxisDrag => axisDragAt(clientY, domainRef.current, dead);
    const applyAxisDrag = (g: AxisDrag, clientY: number) => {
      const dy = clientY - g.startY;
      if (Math.abs(dy) > 2) g.moved = true;
      if (g.dead) return;
      const auto = autoDomainRef.current;
      const autoSpan = Math.max(1e-9, auto[1] - auto[0]);
      const baseSpan = g.base[1] - g.base[0];
      // Bounded scale: at most 6× the auto-fit span out, 0.15× in.
      // The old [0.02×, 40×] bounds were the other half of the bug —
      // a sustained drag ran the domain to absurd ranges and the
      // candles crushed into a sliver or blew up clipped.
      const span = Math.max(autoSpan * 0.15, Math.min(autoSpan * 6, baseSpan * Math.exp(dy * 0.0045)));
      let lo = g.anchor - (1 - g.frac) * span;
      let hi = g.anchor + g.frac * span;
      // Prices never go below zero: when the scaled window would run
      // under $0, shift the whole window up (span preserved) instead
      // of letting the axis go negative.
      if (lo < 0) {
        hi -= lo;
        lo = 0;
      }
      setYDomain([lo, hi]);
    };

    // Press-and-hold scrub disambiguation (TradingView's scheme): a
    // press starts as "maybe" — if it moves beyond a small tolerance
    // before the hold timer fires it becomes a pan; if it is still
    // down (nearly still) when the timer fires it becomes a scrub,
    // and from then on the crosshair follows the finger. A second
    // finger cancels any pending/active scrub into a pinch.
    const HOLD_MS = 280;
    const MOVE_TOL = 10;
    let holdTimer: number | null = null;
    const clearHold = () => {
      if (holdTimer != null) {
        window.clearTimeout(holdTimer);
        holdTimer = null;
      }
    };
    const applyScrub = (clientX: number, clientY: number) => {
      const w = winRef.current;
      const arr = barsRef.current;
      const count = w.end - w.start + 1;
      if (count <= 0 || arr.length === 0) return;
      // The scrub snaps to REAL bars only — never into the future slots.
      const idx = Math.max(w.start, Math.min(Math.min(w.end, arr.length - 1), w.start + Math.round(fracX(clientX) * (count - 1))));
      const bar = arr[idx];
      if (!bar) return;
      // Store the PRICE under the finger (data coordinates, through
      // the current domain and the true plot extent — the same
      // measurement the axis drag uses), never a pixel offset: the
      // layer re-projects it through whatever scale is current when
      // it renders.
      const dom = domainRef.current;
      const frac = Math.max(0, Math.min(1, (clientY - plotTop()) / plotHeight()));
      setScrub({ key: bar.date, label: shortDate(bar.date), price: dom[1] - frac * (dom[1] - dom[0]) });
    };

    type TouchGesture =
      | { kind: "maybe"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number }; near: boolean; baseDom: [number, number] }
      | { kind: "pan"; startX: number; base: { start: number; end: number }; moved: boolean }
      | { kind: "pinch"; d0: number; frac: number; base: { start: number; end: number }; moved: boolean }
      | { kind: "scrub" }
      | { kind: "axis"; drag: AxisDrag };
    let gesture: TouchGesture | null = null;
    let mouseDrag:
      | { kind: "maybe" | "pan" | "scrub"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number }; moved: boolean }
      | { kind: "axis"; drag: AxisDrag }
      | null = null;

    const onTouchStart = (e: TouchEvent) => {
      clearHold();
      if (inBrush(e.target)) {
        gesture = null;
        return;
      }
      const cur = { ...winRef.current };
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      if (e.touches.length === 1 && t0 && inAxis(t0.clientX)) {
        // Claim the touch immediately (the listener is non-passive):
        // on iOS this stops the webview's scroller from taking the
        // vertical drag over before the first touchmove arrives.
        e.preventDefault();
        // A second still tap on the axis within 400ms of the previous
        // one is a double-tap: reset the price scale to auto-fit and
        // swallow this gesture (dead) so it doesn't immediately
        // re-scale.
        const dbl = Date.now() - lastAxisTapRef.current < 400;
        if (dbl) {
          lastAxisTapRef.current = 0;
          setYDomain(null);
        }
        gesture = { kind: "axis", drag: startAxisDrag(t0.clientY, dbl) };
        return;
      }
      if (e.touches.length === 1 && t0) {
        const g: TouchGesture = { kind: "maybe", startX: t0.clientX, startY: t0.clientY, x: t0.clientX, y: t0.clientY, base: cur, near: nearAxis(t0.clientX), baseDom: domainRef.current };
        gesture = g;
        holdTimer = window.setTimeout(() => {
          holdTimer = null;
          if (gesture === g && g.kind === "maybe") {
            gesture = { kind: "scrub" };
            applyScrub(g.x, g.y);
          }
        }, HOLD_MS);
      } else if (e.touches.length === 2 && t0 && t1) {
        setScrub(null);
        gesture = {
          kind: "pinch",
          d0: Math.hypot(t0.clientX - t1.clientX, t0.clientY - t1.clientY),
          frac: fracX((t0.clientX + t1.clientX) / 2),
          base: cur,
          moved: false,
        };
      }
    };
    const onTouchMove = (e: TouchEvent) => {
      const g0 = gesture;
      if (!g0) return;
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      if (g0.kind === "scrub") {
        if (e.touches.length === 1 && t0) {
          e.preventDefault();
          applyScrub(t0.clientX, t0.clientY);
        }
        return;
      }
      if (g0.kind === "axis") {
        if (e.touches.length === 1 && t0) {
          e.preventDefault();
          applyAxisDrag(g0.drag, t0.clientY);
        }
        return;
      }
      let g: TouchGesture = g0;
      if (g0.kind === "maybe") {
        if (!(e.touches.length === 1 && t0)) return;
        g0.x = t0.clientX;
        g0.y = t0.clientY;
        if (Math.hypot(t0.clientX - g0.startX, t0.clientY - g0.startY) <= MOVE_TOL) return;
        clearHold();
        // Started near the right edge and moving mostly vertically:
        // this is an axis scale that began off the (narrow) axis
        // strip — convert it, anchored at the gesture's start point
        // against the domain as it was when the finger landed.
        if (g0.near && Math.abs(t0.clientY - g0.startY) >= Math.abs(t0.clientX - g0.startX) * 1.25) {
          const drag = axisDragAt(g0.startY, g0.baseDom, false);
          gesture = { kind: "axis", drag };
          e.preventDefault();
          applyAxisDrag(drag, t0.clientY);
          return;
        }
        g = { kind: "pan", startX: g0.startX, base: g0.base, moved: false };
        gesture = g;
      }
      if (g.kind === "pan" && e.touches.length === 1 && t0) {
        const dx = t0.clientX - g.startX;
        if (Math.abs(dx) > 3) {
          g.moved = true;
          e.preventDefault();
          panBy(dx, g.base);
        }
      } else if (g.kind === "pinch" && e.touches.length === 2 && t0 && t1) {
        const d = Math.hypot(t0.clientX - t1.clientX, t0.clientY - t1.clientY);
        if (g.d0 > 0 && d > 0) {
          g.moved = true;
          e.preventDefault();
          const count0 = g.base.end - g.base.start + 1;
          zoomAt(g.frac, Math.round(count0 * (g.d0 / d)), g.base);
        }
      }
    };
    const onTouchEnd = () => {
      clearHold();
      if (gesture?.kind === "axis") {
        // A still axis tap arms the double-tap reset for the next one.
        if (!gesture.drag.moved && !gesture.drag.dead) lastAxisTapRef.current = Date.now();
      } else if (gesture?.kind === "scrub") {
        setScrub(null);
        suppressClickUntilRef.current = Date.now() + 400;
      } else if (gesture && (gesture.kind === "pan" || gesture.kind === "pinch") && gesture.moved) {
        suppressClickUntilRef.current = Date.now() + 400;
      }
      gesture = null;
    };
    const onMouseDown = (e: MouseEvent) => {
      if (e.button !== 0 || inBrush(e.target)) return;
      clearHold();
      if (inAxis(e.clientX)) {
        mouseDrag = { kind: "axis", drag: startAxisDrag(e.clientY, false) };
        return;
      }
      const md: { kind: "maybe" | "pan" | "scrub"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number }; moved: boolean } = {
        kind: "maybe",
        startX: e.clientX,
        startY: e.clientY,
        x: e.clientX,
        y: e.clientY,
        base: { ...winRef.current },
        moved: false,
      };
      mouseDrag = md;
      holdTimer = window.setTimeout(() => {
        holdTimer = null;
        if (mouseDrag === md && md.kind === "maybe") {
          md.kind = "scrub";
          applyScrub(md.x, md.y);
        }
      }, HOLD_MS);
    };
    const onMouseMove = (e: MouseEvent) => {
      const md = mouseDrag;
      if (!md) return;
      if (md.kind === "axis") {
        applyAxisDrag(md.drag, e.clientY);
        return;
      }
      if (md.kind === "scrub") {
        applyScrub(e.clientX, e.clientY);
        return;
      }
      if (md.kind === "maybe") {
        md.x = e.clientX;
        md.y = e.clientY;
        if (Math.hypot(e.clientX - md.startX, e.clientY - md.startY) <= MOVE_TOL) return;
        clearHold();
        md.kind = "pan";
      }
      const dx = e.clientX - md.startX;
      if (Math.abs(dx) > 3) {
        md.moved = true;
        panBy(dx, md.base);
      }
    };
    const onMouseUp = () => {
      clearHold();
      const md = mouseDrag;
      if (md?.kind === "scrub") {
        suppressClickUntilRef.current = Date.now() + 400;
        setScrub(null);
      } else if (md && md.kind !== "axis" && md.moved) {
        suppressClickUntilRef.current = Date.now() + 400;
      }
      mouseDrag = null;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const cur = winRef.current;
      const count = cur.end - cur.start + 1;
      zoomAt(fracX(e.clientX), Math.round(count * Math.exp(e.deltaY * 0.0022)), cur);
    };
    const onDblClick = (e: MouseEvent) => {
      if (!inBrush(e.target) && inAxis(e.clientX)) setYDomain(null);
    };
    const onClickCapture = (e: MouseEvent) => {
      if (Date.now() < suppressClickUntilRef.current) {
        e.stopPropagation();
        e.preventDefault();
        suppressClickUntilRef.current = 0;
      }
    };

    el.addEventListener("wheel", onWheel, { passive: false });
    el.addEventListener("dblclick", onDblClick);
    el.addEventListener("touchstart", onTouchStart, { passive: false });
    el.addEventListener("touchmove", onTouchMove, { passive: false });
    el.addEventListener("touchend", onTouchEnd);
    el.addEventListener("touchcancel", onTouchEnd);
    el.addEventListener("mousedown", onMouseDown);
    el.addEventListener("click", onClickCapture, true);
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    return () => {
      clearHold();
      el.removeEventListener("wheel", onWheel);
      el.removeEventListener("dblclick", onDblClick);
      el.removeEventListener("touchstart", onTouchStart);
      el.removeEventListener("touchmove", onTouchMove);
      el.removeEventListener("touchend", onTouchEnd);
      el.removeEventListener("touchcancel", onTouchEnd);
      el.removeEventListener("mousedown", onMouseDown);
      el.removeEventListener("click", onClickCapture, true);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };
  }, []);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5 px-2 pb-2" role="group" aria-label="Chart range">
        {RANGE_PRESETS[tf].map((p, i) => (
          <button
            key={p.label}
            type="button"
            aria-label={`Show ${p.label} of history`}
            aria-pressed={activePreset === i}
            onClick={() => setWin({ start: p.count == null ? 0 : Math.max(0, len - p.count), end: Math.max(0, len - 1) })}
            className="min-h-11 rounded-full px-3.5 text-sm font-semibold"
            style={{ background: activePreset === i ? AMBER : "var(--surface2)", color: activePreset === i ? "#000" : "var(--text)" }}
          >
            {p.label}
          </button>
        ))}
        <RangeCaption from={firstDate} to={lastDate} before={gradeOn(grades, barEnd(firstDate, tf))} after={gradeOn(grades, barEnd(lastDate, tf))} hidden={chipLayout.hidden.length} />
      </div>
      <div ref={chartWrapRef} className="h-80 w-full cursor-grab select-none" style={{ touchAction: "none" }} role="img" aria-label={`Price chart for ${ticker} with candles, the 21-day average price, the nearest price floors and ceilings labelled with price ranges and how often each was tested${zonesTrendlines && zonesTrendlines.targets.length > 0 ? ", recorded sell target lines" : ""}, grade markers, higher/lower high and low labels and the latest close marked${live ? ", plus a live price line at the current trading price" : ""}`}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
            <XAxis dataKey="date" tick={{ fontSize: 9, fill: "var(--dim)" }} tickFormatter={tickFmt} minTickGap={42} tickLine={false} axisLine={{ stroke: "var(--border)" }} />
            {/* allowDataOverflow: the scale's domain is EXACTLY this
                domain — without it Recharts unions the prop domain
                with the displayed data's domain, so the axis scale
                and every overlay layer (which clamp/filter against
                the prop domain) silently disagree whenever a manual
                axis scale is narrower than the visible bars, or the
                window pans into the future slots (whose [0,0] bar
                range dragged the union's bottom to $0). */}
            <YAxis domain={domain} ticks={priceTicks(domain)} allowDataOverflow orientation="right" width={46} tick={{ fontSize: 9, fill: "var(--dim)" }} tickFormatter={axisLabel} tickLine={false} axisLine={false} />
            <Customized component={ZonesBandsLayer} bands={bands} domain={domain} avoidPrices={[closeInfo?.close, live?.price]} firstDate={firstDate} lastDate={lastKey} />
            <Bar dataKey="range" shape={<CandleShape />} isAnimationActive={false} maxBarSize={9} />
            <Line type="monotone" dataKey="ema21" stroke={EMA21C} strokeWidth={1.3} dot={false} connectNulls isAnimationActive={false} name="21-day average price" />
            {hasEma200 && (
              <Line type="monotone" dataKey="ema200" stroke={EMA200C} strokeWidth={1.1} strokeOpacity={0.85} dot={false} connectNulls isAnimationActive={false} name="200-week average price" />
            )}
            <Customized component={GradeMarkersLayer} markers={visibleGradeMarkers} gradeChips={chipLayout} barsByDate={byDate} domain={domain} onTap={onGradeTap} />
            <Customized component={PivotLabelsLayer} pivots={visiblePivots} domain={domain} />
            <Customized component={CloseMarkerLayer} closeInfo={closeInfo} domain={domain} />
            <Customized component={LivePriceLayer} live={live ?? null} domain={domain} firstKey={firstDate} lastKey={lastKey} />
            <Brush
              dataKey="date"
              height={26}
              travellerWidth={14}
              stroke="var(--dim)"
              fill="var(--surface2)"
              startIndex={start}
              endIndex={end}
              tickFormatter={tickFmt}
              onChange={(r: { startIndex?: number; endIndex?: number }) => {
                if (r.startIndex != null && r.endIndex != null) setWin(clampChartWindow(len, futureCount, r.startIndex, r.endIndex));
              }}
            />
            <Customized component={ScrubLayer} scrub={scrub} domain={domain} firstKey={firstDate} lastKey={lastKey} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Intraday chart — the 15-minute view, loaded lazily per ticker via
// getIntraday (real 15m bars; the server falls back to real 30m bars and
// says so when 15m can't be fetched). Same visual language as the daily
// chart: candles, zone bands, plus the per-session VWAP computed
// server-side from
// these bars. The intraday 9/21 EMAs were removed 2026-12-07 (Ani's
// call: they lag and whipsaw on the 15m chart and no decision uses
// them); Daily/Weekly EMAs are untouched. Grade markers draw here
// too (Ani, 2026-12-13: every timeframe): a marker sits on the first
// intraday bar of its ET date when that date is inside the loaded
// intraday window, otherwise it is honestly absent. Zoom is the brush strip, the session presets, and the
// same TradingView-style gestures as the daily chart: pinch zooms in
// AND out around the pinch centre, one-finger drag pans, the mouse
// wheel zooms at the cursor and a mouse drag pans — all driving the
// same window state, so presets, brush and gestures stay in sync.
// ---------------------------------------------------------------------------
const VWAPC = "#8fa6bd";
const ET_TIME_FMT = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" });
const ET_DAY_FMT = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric" });
const ET_HM_FMT = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const ET_KEY_FMT = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" });
function etDateKey(ts: string): string {
  return ET_KEY_FMT.format(new Date(ts));
}
function intraTick(ts: string): string {
  const d = new Date(ts);
  // The 9:30 ET session-open bar carries its date so day boundaries
  // read on the axis; other ticks are clock times.
  return ET_HM_FMT.format(d) === "09:30" ? `${ET_DAY_FMT.format(d)} 9:30` : ET_TIME_FMT.format(d).replace(" ", "");
}

function IntradayChart({ ticker, zonesTrendlines, live, gradeMarkers, onGradeTap }: { ticker: string; zonesTrendlines: ZT | null; live?: LiveLine | null; gradeMarkers: GradeMarker[]; onGradeTap: (m: PlacedMarker) => void }) {
  const api = useDashboardApi();
  const q = useQuery({
    queryKey: ["intraday", ticker],
    queryFn: () => api.getIntraday({ ticker }),
    // Live cadence (2026-12-09, superseding the 2026-12-07 30s/60s):
    // while the regular session is live the chart re-fetches every
    // 5 seconds, so the forming 15-minute candle and the VWAP line's
    // tail (computed server-side from the 1-minute bars, forming bar
    // included) form live on screen; extended sessions poll at 15s;
    // closed, not at all. A short staleTime so a remount or focus
    // never serves a minute-old series as fresh.
    staleTime: 4_000,
    refetchInterval: () => {
      const s = marketState();
      return s === "Open" ? 5_000 : s === "Closed" ? false : 15_000;
    },
  });
  const chartWrapRef = useRef<HTMLDivElement | null>(null);
  const bars = useMemo(() => q.data?.bars ?? [], [q.data]);
  // Markers on 15m (Ani, 2026-12-13): first intraday bar of the marker's
  // ET date; outside the intraday window = not shown. A new grade is a
  // chip by the same rules as on every other timeframe: a window without
  // one opens with the grade in force.
  const grades = useMemo(() => gradeMarkers.filter((m) => m.type === "GradeChange"), [gradeMarkers]);
  const intraMarkers: PlacedMarker[] = useMemo(
    () =>
      gradeMarkers
        .filter((m) => m.type !== "Hold" && m.type !== "GradeChange")
        .map((m) => ({ ...m, barDate: intradayMarkerBarKey(m.date, bars, etDateKey) }))
        .filter((m): m is PlacedMarker => m.barDate != null),
    [gradeMarkers, bars],
  );
  const gradeSteps = useMemo(
    () => gradeStepsByBar(grades.map((m) => ({ ...m, barDate: intradayMarkerBarKey(m.date, bars, etDateKey) })), bars.map((b) => ({ date: b.ts }))),
    [grades, bars],
  );
  const intraByKey = useMemo(
    () => new Map(bars.map((b) => [b.ts, { high: b.high, low: b.low, close: b.close }])),
    [bars],
  );
  const len = bars.length;
  // Session starts: first bar index of each ET date, oldest first.
  const sessionStarts = useMemo(() => {
    const starts: number[] = [];
    let prev = "";
    bars.forEach((b, i) => {
      const k = etDateKey(b.ts);
      if (k !== prev) {
        starts.push(i);
        prev = k;
      }
    });
    return starts;
  }, [bars]);
  const defaultStart = sessionStarts.length >= 2 ? sessionStarts[sessionStarts.length - 2]! : 0;
  const [win, setWin] = useState<{ start: number; end: number } | null>(null);
  const [scrub, setScrub] = useState<ScrubState | null>(null);
  // Manual price scale, same contract as PriceChart: a vertical drag
  // on the right-hand price axis sets it, a double-tap / double-click
  // on the axis clears it, pans and zooms never touch it.
  const [yDomain, setYDomain] = useState<[number, number] | null>(null);
  const start = Math.min(win?.start ?? defaultStart, Math.max(0, len - 1));
  // `end` indexes the EXTENDED series (real bars + future slots) and
  // may overshoot the last bar into future whitespace; `endReal`
  // clamps it to real bars for anything that reads bar values.
  const end = win?.end ?? Math.max(0, len - 1);
  const endReal = Math.min(end, Math.max(0, len - 1));
  // Future slots: half the series again, stepped forward from the
  // last bar on the served interval's own cadence.
  const futureCount = Math.ceil(len / 2);
  const intervalMs = (q.data?.interval === "30m" ? 30 : 15) * 60_000;

  const { domain: autoDomain, data } = useMemo(() => {
    const enriched = bars.map((b) => ({ ...b, date: b.ts, range: [b.low ?? b.close ?? 0, b.high ?? b.close ?? 0] as [number, number] }));
    // Future slots as null-OHLC categories: candles and VWAP
    // draw nothing there; zones extend across.
    const lastBar = bars[bars.length - 1];
    if (lastBar) {
      const t0 = Date.parse(lastBar.ts);
      for (let k = 1; k <= futureCount; k++) {
        const ts = new Date(t0 + k * intervalMs).toISOString();
        enriched.push({ ts, date: ts, open: null, high: null, low: null, close: null, volume: null, ema9: null, ema21: null, vwap: null, range: [0, 0] as [number, number] });
      }
    }
    // Domain from visible 15m candles + NEAR zones only (same rule
    // as daily chartDomain): a distant support/resistance must not
    // compress the session.
    const visible = bars.slice(start, endReal + 1);
    const bands = zonesTrendlines ? drawnZoneBands(zonesTrendlines, "1d") : [];
    return {
      domain: chartDomain({ bars: visible, bands, livePrice: live?.price ?? null }),
      data: enriched,
    };
  }, [bars, start, endReal, zonesTrendlines, futureCount, intervalMs, live]);

  // Effective price domain (manual axis scale over auto-fit) and the
  // window's real / visible edge timestamps — same contract as
  // PriceChart: layers span to lastKey, text and values use lastTs.
  const firstTs = bars[start]?.ts ?? "";
  const lastTs = bars[endReal]?.ts ?? "";
  const lastKey = data[end]?.date ?? lastTs;
  const plotWidth = usePlotWidth(chartWrapRef, len > 0);
  const chipLayout = useMemo(() => layoutGradeChips(gradeSteps, data.slice(start, end + 1).map((d) => d.date), plotWidth), [gradeSteps, data, start, end, plotWidth]);
  const domain = yDomain ?? withChipRoom(autoDomain, chipLayout, PLOT_HEIGHT);

  // --- Gestures: same scheme as PriceChart ---------------------------
  // Pinch (two fingers) zooms around the pinch centre — spreading
  // zooms in, pinching together zooms back out to the full loaded
  // range; a one-finger drag pans; the mouse wheel zooms at the
  // cursor and a mouse drag pans. Every gesture drives the SAME
  // window the session presets and the brush strip control, so
  // presets, brush, Y domain and gestures stay in sync. A gesture
  // that starts on the brush strip is left to Recharts' Brush;
  // gestures starting on the plot belong to pan/pinch. The wrapper
  // carries touch-action:none, so a gesture starting on the chart is
  // captured by the chart — the page never scrolls or zooms under it.
  const winRef = useRef({ start, end });
  winRef.current = { start, end };
  const lenRef = useRef(len);
  lenRef.current = len;
  const barsRef = useRef(bars);
  barsRef.current = bars;
  const domainRef = useRef(domain);
  domainRef.current = domain;
  const autoDomainRef = useRef(autoDomain);
  autoDomainRef.current = autoDomain;
  const futureRef = useRef(futureCount);
  futureRef.current = futureCount;
  const lastAxisTapRef = useRef(0);
  const chartReady = Boolean(q.data?.available) && len > 0;
  useEffect(() => {
    if (!chartReady) return;
    const el = chartWrapRef.current;
    if (!el) return;
    const clampWin = (s: number, e: number): { start: number; end: number } => clampChartWindow(lenRef.current, futureRef.current, s, e);
    // Plot width excludes the right-hand price axis (46px) + chart margins.
    const plotWidth = () => Math.max(120, el.clientWidth - 50);
    const fracX = (clientX: number) => {
      const r = el.getBoundingClientRect();
      return Math.max(0, Math.min(1, (clientX - r.left) / plotWidth()));
    };
    const zoomAt = (frac: number, newCount: number, base: { start: number; end: number }) => {
      const count0 = base.end - base.start + 1;
      const anchor = base.start + frac * (count0 - 1);
      const ns = Math.round(anchor - frac * (newCount - 1));
      setWin(clampWin(ns, ns + newCount - 1));
    };
    const panBy = (dxPx: number, base: { start: number; end: number }) => {
      const count0 = base.end - base.start + 1;
      // Content follows the finger/cursor: dragging right reveals older bars.
      const shift = -Math.round((dxPx / plotWidth()) * count0);
      if (shift !== 0) setWin(clampWin(base.start + shift, base.end + shift));
    };
    const inBrush = (t: EventTarget | null) => t instanceof Element && t.closest(".recharts-brush") != null;

    // Price-axis scaling: same contract as the daily chart — a press
    // starting on the right-hand axis strip drags the price scale
    // (down expands the visible range, up compresses it, anchored on
    // the price under the finger); the manual domain survives pans
    // and zooms; double-tap / double-click on the axis resets it.
    const inAxis = (clientX: number) => clientX - el.getBoundingClientRect().left > el.clientWidth - 64;
    // The wider right-side zone, same as PriceChart: a gesture
    // starting here is classified by DIRECTION once it moves —
    // vertical-dominant becomes an axis scale, horizontal-dominant
    // a pan — because a real finger's reported centre sits well
    // left of the axis labels it covers, and a vertical drag that
    // started off the axis strip was previously classified as a
    // pan (which ignores vertical movement), so the price scale
    // never moved.
    const nearAxis = (clientX: number) => clientX - el.getBoundingClientRect().left > el.clientWidth - 120;
    type AxisDrag = { startY: number; base: [number, number]; anchor: number; frac: number; moved: boolean; dead: boolean };
    // Plot extent measured exactly as in PriceChart: top = wrapper
    // top + the chart's 8px top margin, bottom = the rendered XAxis
    // group's top edge (its axis line sits on the plot's bottom
    // edge). Never the CartesianGrid group's bounding box — that
    // spans only the outermost tick lines, whose inset from the plot
    // edges changes with every domain change, so an anchor measured
    // against it drifted further off on every drag stroke.
    const plotTop = () => el.getBoundingClientRect().top + 8;
    const plotHeight = () => {
      const xa = el.querySelector(".recharts-xAxis");
      const bottom = xa ? xa.getBoundingClientRect().top : el.getBoundingClientRect().bottom - 56;
      return Math.max(1, bottom - plotTop());
    };
    const axisDragAt = (startY: number, dom: [number, number], dead: boolean): AxisDrag => {
      const frac = Math.max(0, Math.min(1, (startY - plotTop()) / plotHeight()));
      return { startY, base: dom, anchor: dom[1] - frac * (dom[1] - dom[0]), frac, moved: false, dead };
    };
    const startAxisDrag = (clientY: number, dead: boolean): AxisDrag => axisDragAt(clientY, domainRef.current, dead);
    const applyAxisDrag = (g: AxisDrag, clientY: number) => {
      const dy = clientY - g.startY;
      if (Math.abs(dy) > 2) g.moved = true;
      if (g.dead) return;
      const auto = autoDomainRef.current;
      const autoSpan = Math.max(1e-9, auto[1] - auto[0]);
      const baseSpan = g.base[1] - g.base[0];
      // Bounded scale, same bounds as PriceChart: [0.15×, 6×] of the
      // auto-fit span (the old [0.02×, 40×] let a sustained drag run
      // the domain to absurd ranges), and the window never goes
      // below $0 — it shifts up, span preserved, instead.
      const span = Math.max(autoSpan * 0.15, Math.min(autoSpan * 6, baseSpan * Math.exp(dy * 0.0045)));
      let lo = g.anchor - (1 - g.frac) * span;
      let hi = g.anchor + g.frac * span;
      if (lo < 0) {
        hi -= lo;
        lo = 0;
      }
      setYDomain([lo, hi]);
    };

    // Press-and-hold scrub: same disambiguation as the daily chart —
    // a press that moves first pans; one held ~280ms nearly still
    // becomes a scrub (crosshair + price tag + time tag, ScrubLayer);
    // a second finger cancels into a pinch.
    const HOLD_MS = 280;
    const MOVE_TOL = 10;
    let holdTimer: number | null = null;
    const clearHold = () => {
      if (holdTimer != null) {
        window.clearTimeout(holdTimer);
        holdTimer = null;
      }
    };
    const applyScrub = (clientX: number, clientY: number) => {
      const w = winRef.current;
      const arr = barsRef.current;
      const count = w.end - w.start + 1;
      if (count <= 0 || arr.length === 0) return;
      // The scrub snaps to REAL bars only — never into the future slots.
      const idx = Math.max(w.start, Math.min(Math.min(w.end, arr.length - 1), w.start + Math.round(fracX(clientX) * (count - 1))));
      const bar = arr[idx];
      if (!bar) return;
      // Store the PRICE under the finger (data coordinates — same
      // rule as PriceChart), never a pixel offset.
      const dom = domainRef.current;
      const frac = Math.max(0, Math.min(1, (clientY - plotTop()) / plotHeight()));
      const d = new Date(bar.ts);
      setScrub({ key: bar.ts, label: `${ET_DAY_FMT.format(d)} ${ET_TIME_FMT.format(d).replace(" ", "")}`, price: dom[1] - frac * (dom[1] - dom[0]) });
    };

    type TouchGesture =
      | { kind: "maybe"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number }; near: boolean; baseDom: [number, number] }
      | { kind: "pan"; startX: number; base: { start: number; end: number } }
      | { kind: "pinch"; d0: number; frac: number; base: { start: number; end: number } }
      | { kind: "scrub" }
      | { kind: "axis"; drag: AxisDrag };
    let gesture: TouchGesture | null = null;
    let mouseDrag:
      | { kind: "maybe" | "pan" | "scrub"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number } }
      | { kind: "axis"; drag: AxisDrag }
      | null = null;

    const onTouchStart = (e: TouchEvent) => {
      clearHold();
      if (inBrush(e.target)) {
        gesture = null;
        return;
      }
      const cur = { ...winRef.current };
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      if (e.touches.length === 1 && t0 && inAxis(t0.clientX)) {
        // Claim the touch immediately (the listener is non-passive):
        // on iOS this stops the webview's scroller from taking the
        // vertical drag over before the first touchmove arrives.
        e.preventDefault();
        // Double-tap on the axis (a second still tap within 400ms):
        // reset the price scale to auto-fit and swallow the gesture.
        const dbl = Date.now() - lastAxisTapRef.current < 400;
        if (dbl) {
          lastAxisTapRef.current = 0;
          setYDomain(null);
        }
        gesture = { kind: "axis", drag: startAxisDrag(t0.clientY, dbl) };
        return;
      }
      if (e.touches.length === 1 && t0) {
        const g: TouchGesture = { kind: "maybe", startX: t0.clientX, startY: t0.clientY, x: t0.clientX, y: t0.clientY, base: cur, near: nearAxis(t0.clientX), baseDom: domainRef.current };
        gesture = g;
        holdTimer = window.setTimeout(() => {
          holdTimer = null;
          if (gesture === g && g.kind === "maybe") {
            gesture = { kind: "scrub" };
            applyScrub(g.x, g.y);
          }
        }, HOLD_MS);
      } else if (e.touches.length === 2 && t0 && t1) {
        setScrub(null);
        gesture = {
          kind: "pinch",
          d0: Math.hypot(t0.clientX - t1.clientX, t0.clientY - t1.clientY),
          frac: fracX((t0.clientX + t1.clientX) / 2),
          base: cur,
        };
      }
    };
    const onTouchMove = (e: TouchEvent) => {
      const g0 = gesture;
      if (!g0) return;
      const t0 = e.touches[0];
      const t1 = e.touches[1];
      if (g0.kind === "scrub") {
        if (e.touches.length === 1 && t0) {
          e.preventDefault();
          applyScrub(t0.clientX, t0.clientY);
        }
        return;
      }
      if (g0.kind === "axis") {
        if (e.touches.length === 1 && t0) {
          e.preventDefault();
          applyAxisDrag(g0.drag, t0.clientY);
        }
        return;
      }
      let g: TouchGesture = g0;
      if (g0.kind === "maybe") {
        if (!(e.touches.length === 1 && t0)) return;
        g0.x = t0.clientX;
        g0.y = t0.clientY;
        if (Math.hypot(t0.clientX - g0.startX, t0.clientY - g0.startY) <= MOVE_TOL) return;
        clearHold();
        // Started near the right edge and moving mostly vertically:
        // an axis scale that began off the axis strip — convert it,
        // anchored at the gesture's start point against the domain
        // as it was when the finger landed (same as PriceChart).
        if (g0.near && Math.abs(t0.clientY - g0.startY) >= Math.abs(t0.clientX - g0.startX) * 1.25) {
          const drag = axisDragAt(g0.startY, g0.baseDom, false);
          gesture = { kind: "axis", drag };
          e.preventDefault();
          applyAxisDrag(drag, t0.clientY);
          return;
        }
        g = { kind: "pan", startX: g0.startX, base: g0.base };
        gesture = g;
      }
      if (g.kind === "pan" && e.touches.length === 1 && t0) {
        const dx = t0.clientX - g.startX;
        if (Math.abs(dx) > 3) {
          e.preventDefault();
          panBy(dx, g.base);
        }
      } else if (g.kind === "pinch" && e.touches.length === 2 && t0 && t1) {
        const d = Math.hypot(t0.clientX - t1.clientX, t0.clientY - t1.clientY);
        if (g.d0 > 0 && d > 0) {
          e.preventDefault();
          const count0 = g.base.end - g.base.start + 1;
          zoomAt(g.frac, Math.round(count0 * (g.d0 / d)), g.base);
        }
      }
    };
    const onTouchEnd = () => {
      clearHold();
      if (gesture?.kind === "axis") {
        // A still axis tap arms the double-tap reset for the next one.
        if (!gesture.drag.moved && !gesture.drag.dead) lastAxisTapRef.current = Date.now();
      } else if (gesture?.kind === "scrub") setScrub(null);
      gesture = null;
    };
    const onMouseDown = (e: MouseEvent) => {
      if (e.button !== 0 || inBrush(e.target)) return;
      clearHold();
      if (inAxis(e.clientX)) {
        mouseDrag = { kind: "axis", drag: startAxisDrag(e.clientY, false) };
        return;
      }
      const md: { kind: "maybe" | "pan" | "scrub"; startX: number; startY: number; x: number; y: number; base: { start: number; end: number } } = {
        kind: "maybe",
        startX: e.clientX,
        startY: e.clientY,
        x: e.clientX,
        y: e.clientY,
        base: { ...winRef.current },
      };
      mouseDrag = md;
      holdTimer = window.setTimeout(() => {
        holdTimer = null;
        if (mouseDrag === md && md.kind === "maybe") {
          md.kind = "scrub";
          applyScrub(md.x, md.y);
        }
      }, HOLD_MS);
    };
    const onMouseMove = (e: MouseEvent) => {
      const md = mouseDrag;
      if (!md) return;
      if (md.kind === "axis") {
        applyAxisDrag(md.drag, e.clientY);
        return;
      }
      if (md.kind === "scrub") {
        applyScrub(e.clientX, e.clientY);
        return;
      }
      if (md.kind === "maybe") {
        md.x = e.clientX;
        md.y = e.clientY;
        if (Math.hypot(e.clientX - md.startX, e.clientY - md.startY) <= MOVE_TOL) return;
        clearHold();
        md.kind = "pan";
      }
      const dx = e.clientX - md.startX;
      if (Math.abs(dx) > 3) panBy(dx, md.base);
    };
    const onMouseUp = () => {
      clearHold();
      if (mouseDrag?.kind === "scrub") setScrub(null);
      mouseDrag = null;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const cur = winRef.current;
      const count = cur.end - cur.start + 1;
      zoomAt(fracX(e.clientX), Math.round(count * Math.exp(e.deltaY * 0.0022)), cur);
    };
    const onDblClick = (e: MouseEvent) => {
      if (!inBrush(e.target) && inAxis(e.clientX)) setYDomain(null);
    };

    el.addEventListener("wheel", onWheel, { passive: false });
    el.addEventListener("dblclick", onDblClick);
    el.addEventListener("touchstart", onTouchStart, { passive: false });
    el.addEventListener("touchmove", onTouchMove, { passive: false });
    el.addEventListener("touchend", onTouchEnd);
    el.addEventListener("touchcancel", onTouchEnd);
    el.addEventListener("mousedown", onMouseDown);
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    return () => {
      clearHold();
      el.removeEventListener("wheel", onWheel);
      el.removeEventListener("dblclick", onDblClick);
      el.removeEventListener("touchstart", onTouchStart);
      el.removeEventListener("touchmove", onTouchMove);
      el.removeEventListener("touchend", onTouchEnd);
      el.removeEventListener("touchcancel", onTouchEnd);
      el.removeEventListener("mousedown", onMouseDown);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };
  }, [chartReady]);

  // The same drawn bands as the daily chart (nearest two zones per
  // side from the zones file, labelled with range + touches, plus
  // any recorded sell-target line) — the intraday path reads
  // against the same decision levels.
  const bands = useMemo(
    () => (zonesTrendlines ? [...drawnZoneBands(zonesTrendlines, "1d"), ...drawnTargetLines(zonesTrendlines)] : []),
    [zonesTrendlines],
  );

  if (q.isPending) return <p className="px-2 py-10 text-center text-sm text-[var(--dim)]">Loading intraday bars for {ticker}…</p>;
  if (!q.data?.available || len === 0) {
    return (
      <p className="px-2 py-10 text-center text-sm leading-snug text-[var(--dim)]">
        No intraday bars for {ticker} — use Daily.
      </p>
    );
  }
  const presets: { label: string; start: number }[] = [
    { label: "Today", start: sessionStarts[sessionStarts.length - 1] ?? 0 },
    { label: "2 days", start: defaultStart },
    { label: "All", start: 0 },
  ];
  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5 px-2 pb-2" role="group" aria-label="Intraday range">
        {presets.map((p) => (
          <button
            key={p.label}
            type="button"
            aria-label={`Show ${p.label} of intraday bars`}
            aria-pressed={start === p.start && end === len - 1}
            onClick={() => setWin({ start: p.start, end: len - 1 })}
            className="min-h-11 rounded-full px-3.5 text-sm font-semibold"
            style={{ background: start === p.start && end === len - 1 ? AMBER : "var(--surface2)", color: start === p.start && end === len - 1 ? "#000" : "var(--text)" }}
          >
            {p.label}
          </button>
        ))}
        <RangeCaption
          from={firstTs ? ET_DAY_FMT.format(new Date(firstTs)) : ""}
          to={lastTs ? `${ET_DAY_FMT.format(new Date(lastTs))} ET` : ""}
          before={firstTs ? gradeOn(grades, etDateKey(firstTs)) : null}
          after={lastTs ? gradeOn(grades, etDateKey(lastTs)) : null}
          hidden={chipLayout.hidden.length}
        />
      </div>
      <div ref={chartWrapRef} className="h-80 w-full cursor-grab select-none" style={{ touchAction: "none" }} role="img" aria-label={`Intraday price chart for ${ticker} with candles, today's average price, price floors and ceilings${live ? ", plus a live price line at the current trading price" : ""}`}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
            <XAxis dataKey="date" tick={{ fontSize: 9, fill: "var(--dim)" }} tickFormatter={intraTick} minTickGap={42} tickLine={false} axisLine={{ stroke: "var(--border)" }} />
            {/* allowDataOverflow: the scale's domain is EXACTLY this
                domain (see PriceChart) — axis and overlays agree
                under every transform. */}
            <YAxis domain={domain} ticks={priceTicks(domain)} allowDataOverflow orientation="right" width={46} tick={{ fontSize: 9, fill: "var(--dim)" }} tickFormatter={axisLabel} tickLine={false} axisLine={false} />
            <Customized component={ZonesBandsLayer} bands={bands} domain={domain} avoidPrices={[live?.price]} firstDate={firstTs} lastDate={lastKey} />
            <Bar dataKey="range" shape={<CandleShape />} isAnimationActive={false} maxBarSize={9} />
            <Line type="monotone" dataKey="vwap" stroke={VWAPC} strokeWidth={1.1} strokeDasharray="4 3" dot={false} connectNulls isAnimationActive={false} name="Today's average price" />
            <Customized component={GradeMarkersLayer} markers={intraMarkers.filter((m) => m.barDate >= firstTs && m.barDate <= lastTs)} gradeChips={chipLayout} barsByDate={intraByKey} domain={domain} onTap={onGradeTap} />
            <Customized component={LivePriceLayer} live={live ?? null} domain={domain} firstKey={firstTs} lastKey={lastKey} />
            <Brush
              dataKey="date"
              height={26}
              travellerWidth={14}
              stroke="var(--dim)"
              fill="var(--surface2)"
              startIndex={start}
              endIndex={end}
              tickFormatter={intraTick}
              onChange={(r: { startIndex?: number; endIndex?: number }) => {
                if (r.startIndex != null && r.endIndex != null) setWin(clampChartWindow(len, futureCount, r.startIndex, r.endIndex));
              }}
            />
            <Customized component={ScrubLayer} scrub={scrub} domain={domain} firstKey={firstTs} lastKey={lastKey} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      {q.data.note && <p className="px-2 pt-1 text-[11px] leading-snug text-[var(--dim)]">{q.data.note}</p>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Ticker detail: price + Desk grade + position, the decision chip,
// the chart (EMAs, zones, grade markers), one valuation
// line, the decision levels, and the position & levels editor. Cut
// 2026-11-26: the marker-count panel, the 12-tile indicator stats
// grid, the valuation tiles / peer table — repeated numbers and
// explanatory prose Ani asked off the detail view. Cut 2026-12-09
// (Ani: too much text, the chart already says it): the NEXT if-then
// box, the distance-to-zones strip, the decision strip's zone prose
// and the closing-window verdict sentence — every statement of
// price-vs-zone / price-vs-level in words. What the chart shows
// (zones, price against them) lives only on the chart; the
// text that remains is what the chart cannot say: the decision
// chip, the position, the valuation line, the levels as data, and
// the editor. No data or level was removed — only restatement.
// ---------------------------------------------------------------------------
// Back-to-board (Ani, 2026-12-13): fixed bottom-LEFT, thumb-reachable
// one-handed on mobile, above the safe-area inset; present in every
// detail state (loading / not-found / loaded) so the way back never
// moves or disappears while scrolling a long detail.
function BackToBoard({ onBack }: { onBack: () => void }) {
  return (
    <button
      type="button"
      onClick={onBack}
      className="fixed bottom-4 left-4 z-30 min-h-12 rounded-full px-5 text-base font-bold shadow-lg"
      style={{ background: AMBER, color: "#000", marginBottom: "env(safe-area-inset-bottom)" }}
      aria-label="Back to board"
    >
      ← Board
    </button>
  );
}

function DetailView({ ticker, onBack, liveAt, liveStale }: { ticker: string; onBack: () => void; liveAt?: string | null; liveStale?: boolean }) {
  const { api, capabilities } = useDashboardRuntime();
  const queryClient = useQueryClient();
  const detailQ = useQuery({
    queryKey: ["detail", ticker],
    queryFn: () => api.getTickerDetail({ ticker }),
    // Self-polling read (2026-12-07 live fix): the open detail view
    // re-reads its payload every 30s while any session is live
    // (120s closed), so the header price and the chart's live line
    // move on their own cadence instead of depending solely on the
    // board's price-refresh mutation invalidating this query.
    refetchInterval: () => (marketState() === "Closed" ? 120_000 : 30_000),
  });
  // Every chart opens on 15 min (Ani, 2026-12-17, superseding the
  // 2026-12-07 Daily default); Daily / Weekly / Monthly are manual
  // switches from the timeframe buttons only.
  const [tf, setTf] = useState<TF>("15m");
  const [tappedMarker, setTappedMarker] = useState<PlacedMarker | null>(null);
  // Levels editing lives behind the "Edit levels" button (2026-12-09:
  // the permanent Levels list + editor card are gone — the chart
  // draws the zones and the header states the position once).
  const [editOpen, setEditOpen] = useState(false);
  const saveMut = useMutation({
    mutationFn: (args: { shares: number | null; entryPrice: number | null; levels: Level[] }) =>
      api.updateSettings({ ticker, shares: args.shares, entryPrice: args.entryPrice, levels: args.levels }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["detail", ticker] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
  // Live session tail (2026-12-09): while the regular session is
  // live, the open detail view polls getLiveSession every 5 seconds
  // — the forming daily candle, the header price and the charts'
  // live line all ride this one fast feed (aggregated server-side
  // from the session's 1-minute bars) instead of waiting for the
  // detail payload's 30-second poll. Extended sessions keep the
  // existing cadence: the query simply does not poll then, and the
  // stored-snapshot values stand.
  const liveSessionQ = useQuery({
    queryKey: ["liveSession", ticker],
    queryFn: () => api.getLiveSession({ ticker }),
    staleTime: 4_000,
    refetchInterval: () => (marketState() === "Open" ? 5_000 : false),
  });

  const detail = detailQ.data;
  const snap = detail?.snapshot ?? null;
  const [sharesText, setSharesText] = useState<string | null>(null);
  const [entryText, setEntryText] = useState<string | null>(null);
  const [levelRows, setLevelRows] = useState<Level[] | null>(null);

  useEffect(() => {
    setTappedMarker(null);
    setSharesText(null);
    setEntryText(null);
    setLevelRows(null);
    setEditOpen(false);
    setTf("15m");
  }, [ticker]);

  if (detailQ.isPending) {
    return (
      <div className="px-4 py-10 text-center">
        <BackToBoard onBack={onBack} />
        <p className="text-[var(--dim)]">Loading {ticker} chart…</p>
      </div>
    );
  }
  if (!detail || !detail.found || !snap) {
    return (
      <div className="px-4 py-10 text-center">
        <BackToBoard onBack={onBack} />
        <p className="text-[var(--dim)]">No data for {ticker} yet — tap Refresh on the board.</p>
      </div>
    );
  }

  const settings = detail.settings;
  const rows = levelRows ?? detail.levels;
  // Live price line (2026-12-06): the price trading NOW — the live
  // regular price while the market is open; in an extended session
  // the extended trade (same honesty guard as livePriceOf: the
  // stored session must match the live one). No session wording —
  // the line is the price, unlabelled. Closed = no line; the close
  // marker already marks the last close. An overnight read older
  // than ~40 minutes in the live session is flagged stale so the
  // layer renders it aged (muted) — visual only, never a label.
  // The fast live-session feed, when it has data: during the regular
  // session its price (the latest 1-minute trade, seconds old) wins
  // over the stored snapshot's price everywhere on this view.
  const liveSess = liveSessionQ.data?.available ? liveSessionQ.data : null;
  const liveLine: LiveLine | null = (() => {
    const state = marketState();
    if (state === "Open") {
      const p = liveSess?.price ?? snap.price;
      return p != null ? { price: p } : null;
    }
    const ext = liveExtPrint(snap);
    return ext && { price: ext.price, stale: ext.label === "Overnight" && Date.now() - ext.readMs > OVERNIGHT_STALE_MS };
  })();
  // The header's ONE price (2026-12-06 one-price rule): the live
  // price from livePriceOf, with its $ change vs the prior close.
  // While the regular session is live the 5-second live-session feed
  // overrides the stored price (same one-price rule — its % is still
  // measured against the prior close).
  const lpStored = livePriceOf(snap);
  const lp: LivePrice | null =
    liveSess?.price != null && marketState() === "Open"
      ? {
          price: liveSess.price,
          pctVsPrev: snap.prevClose != null && snap.prevClose > 0 ? (liveSess.price / snap.prevClose - 1) * 100 : snap.changePercent,
          aged: false,
        }
      : lpStored;
  const lpChange = lp != null && snap.prevClose != null ? lp.price - snap.prevClose : snap.change;
  // Valuation, one line only (2026-11-26 simplification): the board's
  // one comparison metric — EV / fwd sales (NTM) against the name's
  // OWN historical average EV/S — plus the multiple-implied fair-value
  // range. The sector verdict and the FV range already sit on the
  // name's watchlist row; the tiles grid and peer table that used to
  // repeat them here are gone. A missing forward is never papered
  // over with a different-basis number.
  const valGroup = detail.valuationPeerGroup;
  const isEtf = ["QQQ", "SPY", "XLE", "SCHD", "VIXY", "DRAM", "SMH", "VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"].includes(snap.ticker);
  // Per-ticker display metric (2026-12-15 audit): EV/Fwd Sales only
  // for loss-making neoclouds, Fwd P/E for profitable names,
  // EV/EBITDA for energy, P/E + P/B for JPM, none for ETFs — against
  // the true peer-group MEDIAN (anchor median for two-name groups).
  // No EV/Forward Sales where that is the wrong metric, and a
  // missing multiple renders n/a, never a substituted basis.
  const metricValue =
    valGroup == null
      ? null
      : valGroup.metric === "evSalesForward"
        ? snap.evSalesForward
        : valGroup.metric === "evEbitda"
          ? snap.evEbitda
          : snap.peForward;
  const vsMedianPct =
    metricValue != null && valGroup?.median != null && valGroup.median > 0
      ? (metricValue / valGroup.median - 1) * 100
      : null;
  const histLabel = histWindowLabel(snap.evHistQuarters);
  // Its own average is on past-year sales, so today's multiple beside it
  // is too. Set against the next-year multiple, IREN read about 55% below
  // its own past while it stood at four times it (2.4× and 21.5× against
  // an average near 5.3×, the November figures kept in compose/snapshot).
  const nowVsHistPct =
    snap.evSales != null && snap.evHistAvg != null && snap.evHistAvg > 0
      ? (snap.evSales / snap.evHistAvg - 1) * 100
      : null;
  // Fair-value range (peer-median + own-history EV/S anchors) only
  // where EV/Fwd Sales is the metric — the neoclouds. Everywhere
  // else that range would price the name on the wrong metric.
  const fv = valGroup?.metric === "evSalesForward" ? fairValueOf(snap, valGroup) : { peer: null, hist: null, low: null, high: null };
  // Peer bars on the group's own metric: this name + peers carrying
  // the multiple + the median (or anchor-median) bar. No-peer
  // singletons (JPM/NEE/UNH/ANET/CLS/ETN) get no bars — a name is
  // never charted against itself.
  const peerBars = (() => {
    if (!valGroup || valGroup.noPeers || metricValue == null) return null;
    const peerValue = (peer: PeerGroup["peers"][number]): number | null =>
      valGroup.metric === "evSalesForward" ? peer.evSalesForward : valGroup.metric === "evEbitda" ? peer.evEbitda : peer.peForward;
    const entries = [
      { ticker: snap.ticker, value: metricValue },
      ...valGroup.peers
        .filter((peer) => peer.ticker !== snap.ticker && peerValue(peer) != null)
        .map((peer) => ({ ticker: peer.ticker, value: peerValue(peer)! })),
    ];
    if (entries.length < 2) return null;
    const medianBar =
      valGroup.median != null
        ? [{ ticker: valGroup.anchorLabel ? "Anchor" : "Median", value: valGroup.median }]
        : [];
    return [...entries, ...medianBar];
  })();
  const peerMax = peerBars ? Math.max(...peerBars.map((b) => b.value)) : 0;
  const hasVal = isEtf || valGroup != null;
  // The forming daily candle (2026-12-09 live pass): on the Daily
  // view during the regular session, the live-session feed's forming
  // bar (aggregated server-side from the session's 1-minute bars)
  // replaces the stored series' today bar — or is appended when the
  // stored series has no today bar yet — so the in-progress candle
  // forms live at the feed's 5-second cadence. Its 21 EMA point is
  // the standard EMA step off the previous bar's stored EMA, the
  // same recursion the server uses; the stored series re-takes the
  // bar at the next refresh. Weekly / monthly period bars keep the
  // stored series (their forming bars settle on the existing polls).
  const dailyBars: ChartBar[] = (() => {
    const fb = liveSess?.bar;
    if (!fb || marketState() !== "Open") return detail.bars;
    const bars = detail.bars;
    const lastBar = bars[bars.length - 1];
    if (!lastBar) return bars;
    const k21 = 2 / 22;
    if (lastBar.date === fb.date) {
      const prevEma = bars[bars.length - 2]?.ema21 ?? null;
      const patched: ChartBar = {
        ...lastBar,
        open: fb.open,
        high: fb.high,
        low: fb.low,
        close: fb.close,
        volume: fb.volume ?? lastBar.volume,
        ema21: prevEma != null ? fb.close * k21 + prevEma * (1 - k21) : lastBar.ema21,
      };
      return [...bars.slice(0, -1), patched];
    }
    if (lastBar.date < fb.date) {
      const appended: ChartBar = {
        date: fb.date,
        open: fb.open,
        high: fb.high,
        low: fb.low,
        close: fb.close,
        volume: fb.volume,
        ema9: null,
        ema21: lastBar.ema21 != null ? fb.close * k21 + lastBar.ema21 * (1 - k21) : null,
        ema50: null,
        ema200: null,
      };
      return [...bars, appended];
    }
    return bars;
  })();
  const chartBars: ChartBar[] = tf === "1w" ? detail.weeklyBars : tf === "1mo" ? detail.monthlyBars : dailyBars;
  // Sleeve Hold markers are excluded from the chart entirely — only the
  // sleeve's Buy / Sell / Trim arrows draw; a year-long hold (MU)
  // otherwise drew a dot at every session. Desk markers are all
  // GradeChange chips (never Hold).
  const arrowMarkers = detail.gradeMarkers.filter((m) => m.type !== "Hold");
  // Markers resolved onto THIS timeframe's bars (daily: the session's
  // own bar; weekly: the week containing the session; monthly: the
  // session's calendar month). Grade-transition chips collapse to at
  // most one per bar — the LAST transition falling in that bar (daily
  // bars hold at most one session, so daily is unaffected). Markers
  // with no bar on this timeframe are dropped here.
  // Re-resolve against the bars actually served (period containment),
  // so a stale payload week/month date can never strand a chip off
  // its bar — the payload fields and this agree by construction.
  const resolvedMarkers = resolveMarkerBars(arrowMarkers, detail.bars, detail.weeklyBars, detail.monthlyBars);
  const onThisChart = (m: (typeof resolvedMarkers)[number]) => (tf === "1w" ? m.weekBarDate : tf === "1mo" ? m.monthBarDate : m.barDate) as string | null;
  const chartArrows = resolvedMarkers
    .filter((m) => m.type !== "GradeChange")
    .map((m) => ({ ...m, barDate: onThisChart(m) }))
    .filter((m): m is GradeMarker & { barDate: string } => m.barDate != null);
  // New grades, bar by bar. One without a bar of its own (a missing
  // session) goes to the next bar, one older than the chart opens it.
  const grades = resolvedMarkers.filter((m) => m.type === "GradeChange");
  // Tap-panel close comes from the chart's own daily bar, never the
  // marker payload: history/sleeve marker prices are adjusted closes
  // (SNDK's read 8x the traded close after its split). Daily view
  // only — a weekly/monthly bar close is the period's, not the day's.
  const tappedClose =
    tappedMarker && tf === "1d"
      ? (dailyBars.find((b) => b.date === tappedMarker.date)?.close ?? null)
      : null;
  const gradeSteps = gradeStepsByBar(grades.map((m) => ({ ...m, barDate: onThisChart(m) ?? barAtOrNext(m.date, chartBars) })), chartBars);
  // The still-open position's entry: the last Buy not followed by a full
  // exit (Sell). When that Buy predates the DAILY series (barDate null —
  // MU's 2025-10-15 entry vs the provider's 2025-10-27 daily cap) the
  // daily chart would otherwise show no entry signal at all, so it is
  // ANCHORED to the first daily bar — a fixed bar — drawn dashed with
  // its true date on a label chip (see GradeMarkersLayer). It moves
  // with the candles under pan/zoom like every other marker and scrolls
  // off only when its anchor bar does. Weekly/Monthly bars reach the
  // entry's own date, so no anchor there.
  // The anchored entry is the SLEEVE's open position only — Desk
  // grade chips are the grading itself, never a position entry,
  // so they never anchor.
  let openEntry: GradeMarker | null = null;
  for (const m of detail.gradeMarkers) {
    if (m.origin !== "sleeve") continue;
    if (m.type === "Buy") openEntry = m;
    else if (m.type === "Sell") openEntry = null;
  }
  const firstDailyDate = detail.bars[0]?.date ?? null;
  const anchoredEntry: PlacedMarker | null =
    tf === "1d" && openEntry != null && openEntry.barDate == null && firstDailyDate != null
      ? { ...openEntry, barDate: firstDailyDate, anchored: true }
      : null;
  const chartMarkers: PlacedMarker[] = anchoredEntry ? [...chartArrows, anchoredEntry] : chartArrows;
  // Counts split by origin: Buy / Sell / Trim are the SLEEVE's trades
  // only; grade transitions are counted separately as changes, never
  // folded into a trade count. Off-chart = markers with NO bar on this
  // timeframe (transitions merged into a shared weekly/monthly bar are
  // placed, not off-chart).
  const sleeveMarkersAll = detail.gradeMarkers.filter((m) => m.origin === "sleeve");
  const gradeCounts = {
    buy: sleeveMarkersAll.filter((m) => m.type === "Buy").length,
    sell: sleeveMarkersAll.filter((m) => m.type === "Sell").length,
    trim: sleeveMarkersAll.filter((m) => m.type === "Trim").length,
  };
  // The nearest decision edges around the close — used ONLY to
  // decide whether the closing-window countdown shows (its presence
  // gate); the edges themselves are drawn on the chart as labelled
  // bands and are not rendered as text anywhere on this view
  // (2026-12-09 trim).
  const zt = detail.zonesTrendlines;
  // The stamp's weekly EMA is the weekly chart line's own last value
  // (computed from the displayed weekly bars), so the number on
  // screen always matches the line; the zones file's weekly-trend
  // read can differ by cents (its own series / pre-final prints).
  const lastWkBar = detail.weeklyBars[detail.weeklyBars.length - 1];
  const wkEma21 = lastWkBar?.ema21 ?? zt?.weeklyTrend?.ema21 ?? null;
  const edges = zt ? decisionEdges(zt) : null;
  // Closing window — the last 15 minutes of the regular session, when
  // a level in play is decided. Shown only when the live price is at,
  // beyond or inside a decision zone (or within 2% of its near edge).
  // It carries ONLY the countdown (2026-12-09 trim): what a close at
  // the current price would mean is read off the chart — the live
  // price line against the zone bands — not restated in words. A
  // touch is not a close; this exists for the minutes when a touch
  // can become one.
  const cw = (() => {
    const { tradingDay, minutes } = etNowParts();
    if (!tradingDay || minutes < 945 || minutes >= 960 || !edges || snap.price == null) return null;
    const price = snap.price;
    // In play = inside a zone, beyond its far edge, or within 2% of
    // its near edge — the same reach the old verdict lines used.
    const inPlay =
      (edges.inside != null && price >= edges.inside.lo && price <= edges.inside.hi) ||
      (edges.below != null && (price <= edges.below.hi || (price - edges.below.hi) / price <= 0.02)) ||
      (edges.above != null && (price >= edges.above.lo || (edges.above.lo - price) / price <= 0.02));
    if (!inPlay) return null;
    return { mins: 960 - minutes };
  })();
  return (
    <div style={{ paddingBottom: "calc(14rem + env(safe-area-inset-bottom))" }}>
      <BackToBoard onBack={onBack} />
      <div className="px-4 pt-2">
        <div className="mt-3 flex items-start justify-between gap-3">
          <div>
            <div className="text-2xl font-bold tracking-tight">{snap.ticker}</div>
            <div className="text-sm text-[var(--dim)]">{snap.name}</div>
          </div>
          <div className="text-right">
            <div className={`mono text-3xl font-bold ${lp?.aged ? "opacity-55" : ""}`}>${fmt(lp?.price ?? snap.price)}</div>
            <div className={`mono text-sm font-semibold ${lp?.aged ? "opacity-55" : ""}`} style={{ color: dirColor(lp?.pctVsPrev ?? snap.changePercent) }}>
              {pct(lp?.pctVsPrev ?? snap.changePercent)} ({lpChange != null ? `${lpChange >= 0 ? "+" : ""}${fmt(lpChange)}` : "—"})
            </div>
            {liveAt != null &&
              marketState() !== "Closed" &&
              (liveStale ? (
                <div className="mono mt-0.5 text-[11px] font-semibold" style={{ color: AMBER }}>
                  Not live
                </div>
              ) : (
                <div className="mono mt-0.5 text-[11px] text-[var(--dim)]">
                  <span style={{ color: UP }}>● Live</span> · {clockET(liveAt)}
                </div>
              ))}
          </div>
        </div>
        {detail.desk && (
          <p className="mono mt-2 text-sm font-semibold">
            Grade {detail.desk.grade}
            {detail.desk.tenureDays != null && <> · {tenureLabel(detail.desk.tenureDays)}</>}
            {detail.desk.change ? (
              <span className="font-normal text-[var(--dim)]">
                {" "}
                · {detail.desk.change.from} → {detail.desk.change.to} {monDay(detail.desk.change.date)}
                {displayGradeChangeWhy(detail.desk.change.why) && (
                  <> — {displayGradeChangeWhy(detail.desk.change.why)}</>
                )}
              </span>
            ) : (
              // No recorded Desk change (merged names, unchanged
              // tracked names): the last historical grade change from
              // the chart markers, so the grade's history reads here
              // too instead of a bare letter (2026-12-15).
              (() => {
                const changes = detail.gradeMarkers.filter((m) => m.type === "GradeChange" && m.fromGrade);
                const last = changes[changes.length - 1];
                return last ? (
                  <span className="font-normal text-[var(--dim)]">
                    {" "}
                    · {last.fromGrade} → {last.gradeLabel ?? last.grade} {shortDateMY(last.date)}
                    {last.origin === "history" && <>, worked out later with today's formula</>}
                    {displayGradeChangeWhy(last.why) && <> — {displayGradeChangeWhy(last.why)}</>}
                  </span>
                ) : null;
              })()
            )}
          </p>
        )}
        {(() => {
          // Grade vs price, stated plainly (MU A+ while dropping,
          // 2026-12-29): a high business/value grade can sit on a
          // falling price, and the header must say so instead of
          // letting A+ read as "buy / stops falling". Completed
          // closes only; calm names render nothing.
          const line = gradePriceDropLine(detail.desk?.grade, recentPriceMove(detail.bars));
          return line ? (
            <p className="mono mt-2 rounded-xl bg-[var(--surface2)] px-3 py-2 text-sm font-semibold leading-snug" role="status">
              <span style={{ color: DOWN }}>Price check —</span> {line.replace(/^Price is dropping: /, "")}
            </p>
          ) : null;
        })()}
        {/* Position, up with the price where a decision reads it —
            it used to exist only inside the editor at the bottom,
            stated twice on the page (2026-11-26 simplification).
            IRE fold (2026-12-06): on IREN's detail only, the tag
            "IRE N shares" sits right after IREN's own share count —
            IRE is folded under its non-leveraged reference name and
            has no detail view of its own. */}
        {(() => {
          const ph = (detail as { positionHeader?: { shares: number | null; contracts: number | null; strike: number | null; expiry: string | null; avgCost: number | null; value?: number | null; bookValue: number; equalRiskPct?: number | null; equalRiskNowPct?: number | null } | null }).positionHeader;
          if (ph && lp != null && (ph.shares != null || ph.contracts != null)) {
            const val = ph.shares != null ? ph.shares * lp.price : null;
            // Share of the stocks held (cash and sold puts are not in the
            // base, so not "account value"), this name at one price on both
            // sides: the live one.
            const base = ph.bookValue + (val != null && ph.value != null ? val - ph.value : 0);
            const ofStocks = val != null && base > 0 ? (val / base) * 100 : null;
            return (
              <p className="mono mt-2 text-sm font-semibold">
                You hold {ph.shares != null ? `${ph.shares.toLocaleString()} shares` : `${ph.contracts} short $${ph.strike} puts${ph.expiry ? ` ${ph.expiry}` : ""}`}
                {detail.ireShares != null && ticker === "IREN" && (
                  <span className="ml-2 rounded-full bg-[var(--surface2)] px-2 py-0.5 text-[11px] font-semibold text-[var(--dim)]">IRE {detail.ireShares.toLocaleString("en-US")} shares</span>
                )}
                {ph.avgCost != null && <span className="font-normal text-[var(--dim)]"> · {ph.contracts != null ? `credit $${fmt(ph.avgCost)} per share` : `average cost $${fmt(ph.avgCost)} · ${pct((lp.price / ph.avgCost - 1) * 100)}`}</span>}
                {val != null && <> · ${val.toLocaleString("en-US", { maximumFractionDigits: 0 })}{ofStocks != null && <span className="font-normal text-[var(--dim)]"> · {fmt(ofStocks, 1)}% of your stocks</span>}{ph.equalRiskPct != null && ph.equalRiskNowPct != null && <span className="font-normal text-[var(--dim)]"> · at equal risk {fmt(ph.equalRiskPct, 0)}%{ticker === "IREN" && detail.ireShares != null ? `, now ${fmt(ph.equalRiskNowPct, 0)}% with IRE at 2×` : ""} · information only, not confirmed after 2017</span>}</>}
              </p>
            );
          }
          return null;
        })()}
        {!(detail as { positionHeader?: unknown }).positionHeader && settings?.shares != null && settings.shares > 0 && lp != null && (
          <p className="mono mt-2 text-sm font-semibold">
            You hold {settings.shares.toLocaleString()} shares
            {detail.ireShares != null && ticker === "IREN" && (
              <span className="ml-2 rounded-full bg-[var(--surface2)] px-2 py-0.5 text-[11px] font-semibold text-[var(--dim)]">
                IRE {detail.ireShares.toLocaleString("en-US")} shares
              </span>
            )}{" "}
            · ${(settings.shares * lp.price).toLocaleString("en-US", { maximumFractionDigits: 0 })}
            {settings.entryPrice != null && (
              <span className="font-normal text-[var(--dim)]">
                {" "}· {pct(((lp.price - settings.entryPrice) / settings.entryPrice) * 100)} vs your buy price ${fmt(settings.entryPrice)}
              </span>
            )}
          </p>
        )}
        {detail.liveGuard && (
          <div className="mt-3 rounded-xl border px-3 py-2 text-sm font-medium" style={{ borderColor: AMBER, color: AMBER }} role="status">
            Big event window — wait to buy: {detail.liveGuard}
          </div>
        )}
        {detail.liveDowngrade && (
          <div className="mt-3 rounded-xl bg-[var(--surface2)] px-3 py-2 text-sm font-medium" role="status">
            Downgraded — {detail.liveDowngrade}
          </div>
        )}
        {detail.earningsBlock && (
          <div className="mt-3 rounded-xl bg-[var(--surface2)] px-3 py-2 text-sm font-medium" role="status">
            Earnings — {detail.earningsBlock}
          </div>
        )}
      </div>

      {/* The NEXT if-then box no longer renders here (2026-12-09
          trim): its lines restated the price's position against the
          pivot / support / resistance rungs in prose — the chart
          draws the zones, the live price line and the levels, and
          the Levels list below keeps every rung as data. The
          decision itself is the strip's chip under this block. The
          server still composes the payload field; it is simply not
          rendered on this view. */}
      {cw && (
        <div className="mx-4 mt-3 rounded-2xl border-2 px-4 py-3" style={{ borderColor: AMBER, background: "var(--surface)" }} role="alert">
          <span className="text-sm font-bold" style={{ color: AMBER }}>
            Near the close · {cw.mins} minutes left to trade
          </span>
        </div>
      )}

      {/* Live decision strip — held names only (the server serves it
          only for the current-holdings.json set): the trim gate's
          chip off the live price, directly above the chart whose
          bands and live line carry the zone detail itself. */}
      {detail.decisionStrip && <DecisionStrip strip={detail.decisionStrip} />}

      {/* The distance-to-zones strip that sat here is gone
          (2026-12-09 trim): "▼ $X–$Y support · +Z%" / "Inside $X–$Y ·
          % to a break close" restated in words exactly what the
          chart draws — the labelled zone bands and the live price
          line's position against them. The zones, their ranges and
          the price all stay on the chart; nothing is repeated here. */}

      <div className="mt-3 bg-[var(--surface)] px-2 py-3">
        <div className="flex gap-1.5 px-2" role="group" aria-label="Chart timeframe">
          {(
            [
              ["15m", "15 min"],
              ["1d", "Daily"],
              ["1w", "Weekly"],
              ["1mo", "Monthly"],
            ] as [TF, string][]
          ).map(([v, label]) => (
            <button
              key={v}
              type="button"
              aria-label={`${label} chart`}
              aria-pressed={tf === v}
              onClick={() => setTf(v)}
              className="min-h-11 flex-1 rounded-full text-sm font-bold"
              style={{ background: tf === v ? AMBER : "var(--surface2)", color: tf === v ? "#000" : "var(--text)" }}
            >
              {label}
            </button>
          ))}
        </div>
        {tf === "15m" ? (
          <div className="pt-2">
            <IntradayChart key={`${ticker}-15m`} ticker={ticker} zonesTrendlines={detail.zonesTrendlines} live={liveLine} gradeMarkers={detail.gradeMarkers} onGradeTap={(m) => setTappedMarker(m)} />
          </div>
        ) : (
          chartBars.length > 0 && (
            <div className="pt-2">
              <PriceChart
                key={`${ticker}-${tf}`}
                bars={chartBars}
                gradeMarkers={chartMarkers}
                gradeSteps={gradeSteps}
                grades={grades}
                zonesTrendlines={detail.zonesTrendlines}
                live={liveLine}
                tf={tf}
                ticker={ticker}
                onGradeTap={(m) => setTappedMarker(m)}
              />
            </div>
          )
        )}
        {/* Ani Dec 31: no grade strip/blocks. Chart markers only at grade-change dates, new grade letter only. */}
        {zt && (
          <p className="mono px-2 pt-2 text-[11px] leading-snug text-[var(--dim)]">
            Price floors and ceilings are past turning points, not proven to hold · as of {shortDate(zt.asOf)}
            {detail.nextCatalyst && (
              <>
                {" "}
                · {detail.nextCatalyst.label.split(" — ")[0]} {shortDate(detail.nextCatalyst.date)} ·{" "}
                {tradingDaysText(detail.nextCatalyst.date, detail.nextCatalyst.tradingDays)}
              </>
            )}
            {zt.weeklyTrend && zt.weeklyTrend.direction !== "unknown" && (
              <>
                {" "}
                · Weekly trend: {zt.weeklyTrend.direction}
                {wkEma21 != null && <> (21-week average ${fmt(wkEma21)})</>}
              </>
            )}
          </p>
        )}
        {/* Congestion-support gap (2026-12-17): when the first daily
            price floor sits far below the close, the nearer downside
            levels are stated first, in words, under the chart — the
            far zone is the deeper floor only. Null (nothing renders)
            for a normal name whose floor is near the close. */}
        {zt && downsideLine(zt) && (
          <p className="mono px-2 pt-1.5 text-[13px] font-semibold leading-snug">{downsideLine(zt)}</p>
        )}
        <div className="mono flex flex-wrap gap-x-4 gap-y-1 px-2 pt-2 text-[11px] text-[var(--dim)]">
          {/* The line is 21 of the chart's own bars, so weeks or months there. */}
          {tf !== "15m" && <span style={{ color: EMA21C }}>— 21-{tf === "1w" ? "week" : tf === "1mo" ? "month" : "day"} average</span>}
          {tf === "15m" && <span style={{ color: VWAPC }}>┄ Today's average price</span>}
          {tf === "1w" && chartBars.some((b) => b.ema200 != null) && <span style={{ color: EMA200C }}>— 200-week average</span>}
          {gradeSteps.length > 0 && (
            <span>
              ▭ New grade, on the day it changed, pale: already in force where the view begins{tf === "1w" || tf === "1mo" ? `. Several in one ${tf === "1w" ? "week" : "month"}: the last on top, a lower or higher one on the way below it. Tap for dates` : ""}
            </span>
          )}
          {detail.desk && grades.length === 0 && (
            <span>Grade {detail.desk.grade} from its holdings — no daily grade history to mark on this chart</span>
          )}
          {tf !== "15m" && gradeCounts.buy + gradeCounts.sell + gradeCounts.trim > 0 && (
            <>
              <span>Paper-test trades:</span>
              {gradeCounts.buy > 0 && <span style={{ color: ACTION_INK.buy }}>▲ Buy</span>}
              {gradeCounts.sell > 0 && <span style={{ color: ACTION_INK.sell }}>▼ Sell</span>}
              {gradeCounts.trim > 0 && <span style={{ color: ACTION_INK.trim }}>▼ Trim</span>}
            </>
          )}
          {tf !== "15m" && <span>H, L: turning highs and lows, ↑↓ against the one before</span>}
        </div>
      </div>

      {/* Analyst breakdown strip (2026-12-09, rewritten same night
          per Ani's audit: the vote-code line — "C · -0.55 · Fund +1
          · Tech −1 · Val 0×3 · Rot 0 · Sent 0" — was "extremely
          bad… just some score that is jargon"). Now each analyst
          gets ONE plain-language reason sentence, composed
          server-side from served facts (see the analyst-reasons
          block in actions.ts): what the business is doing, cheap or
          expensive vs peers, leading or lagging its basket, and
          what the last earnings release actually said. No vote
          codes, no conviction number. FOUR analysts since the
          2026-12-10 test #101 adoption removed the technical
          analyst from the live grade — no Technical row. All four
          always shown; the veto-cap and stale-tone lines appear
          only when they bind. Additive to the Desk grade in the
          header; never a second grade display. */}
      {detail.analyst && (
        <div className="mx-4 mt-3 space-y-1" aria-label={`Why ${snap.ticker} has this grade`}>
          {/* No Buy/Sell pill for a fund (2026-12-30): it only restated a
              grade change, and the buy rule behind it failed test #143. */}
          {(
            [
              ["Business", detail.analyst.reasons.fund],
              ["Value", detail.analyst.reasons.value],
              ["Strength", detail.analyst.reasons.rot],
              [
                "Earnings",
                detail.analyst.reasons.sentDate
                  ? `(${shortDateMY(detail.analyst.reasons.sentDate)}) ${detail.analyst.reasons.sent}`
                  : detail.analyst.reasons.sent,
              ],
            ] as [string, string][]
          ).filter(([, text]) => text && text.trim() !== "").map(([label, text]) => (
            <p key={label} className="mono text-[13px] leading-snug">
              <span className="font-bold">{label}</span> <span className="text-[var(--dim)]">—</span> {text}
            </p>
          ))}
          {detail.analyst.vetoCap && (
            <p className="mono text-[13px] font-semibold leading-snug" style={{ color: AMBER }}>
              Grade held at {detail.analyst.vetoCap} — one negative check limits it.
            </p>
          )}
          {detail.analyst.toneStale && (
            <p className="mono text-[13px] leading-snug text-[var(--dim)]">
              Earnings read may be out of date.
            </p>
          )}
        </div>
      )}

      {tappedMarker && (
        <div className="mx-4 mt-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4" role="dialog" aria-label="Grade marker detail">
          <div className="flex items-start justify-between gap-2">
            <div
              className="mono text-base font-bold"
              style={tappedMarker.type === "GradeChange" ? undefined : { color: ACTION_INK[actionKindOf(tappedMarker.type)] }}
            >
              {tappedMarker.type === "GradeChange"
                ? tappedMarker.bar?.opening
                  ? `Grade ${newGradeOf(tappedMarker)} where this view begins`
                  : tappedMarker.fromGrade == null
                    ? `First grade: ${newGradeOf(tappedMarker)}`
                    : `Grade ${tappedMarker.fromGrade} → ${newGradeOf(tappedMarker)}`
                : `Paper test: ${tappedMarker.type === "Buy" ? "▲ Buy" : tappedMarker.type === "Trim" ? "▼ Trim" : "▼ Sell"}`}
            </div>
            <button type="button" onClick={() => setTappedMarker(null)} className="min-h-11 min-w-11 rounded-full bg-[var(--surface2)] text-base" aria-label="Close grade marker detail">
              ✕
            </button>
          </div>
          {(tappedMarker.bar?.steps.length ?? 0) > 1 && (
            <ul className="mono mt-1 space-y-0.5 text-sm" aria-label="Every new grade in this bar">
              {tappedMarker.bar!.steps.map((s) => (
                <li key={s.date}>
                  {shortDate(s.date)}: {s.fromGrade ?? "none"} → {newGradeOf(s)}
                </li>
              ))}
            </ul>
          )}
          <div className="mono text-sm text-[var(--dim)]">
            {/* With the year: monthly charts reach back to 2021. */}
            {tappedMarker.bar?.opening ? `since ${shortDate(tappedMarker.date)}` : shortDate(tappedMarker.date)}
            {tappedClose != null && tappedClose > 0 && <> · close ${fmt(tappedClose)}</>}
            {tappedMarker.anchored ? " · before daily bars" : ""}
            {tappedMarker.type !== "GradeChange" && tappedMarker.grade != null ? ` · grade ${tappedMarker.grade}` : ""}
          </div>
          {tappedMarker.origin === "history" && (
            <p className="mono mt-2 text-sm">
              Worked out later with today's formula, not a grade given that day.
              {tappedMarker.fromGrade == null && " Grades begin here, earlier bars have none."}
            </p>
          )}
          {tappedMarker.type === "GradeChange" && displayGradeChangeWhy(tappedMarker.why) && (
            <p className="mono mt-2 text-sm">
              <span className="font-bold">Why</span> <span className="text-[var(--dim)]">—</span>{" "}
              {displayGradeChangeWhy(tappedMarker.why)}
            </p>
          )}
          {tappedMarker.type !== "GradeChange" && (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
              <li>{tappedMarker.reason}</li>
              {tappedMarker.sharesBefore != null && tappedMarker.sharesAfter != null && (
                <li>
                  Shares {sharesFmt(tappedMarker.sharesBefore)} → {sharesFmt(tappedMarker.sharesAfter)}
                </li>
              )}
              {tappedMarker.origin !== "desk" && (
                <li>
                  Share of the test portfolio {fmt(tappedMarker.pctBefore, 1)}% → {fmt(tappedMarker.pctAfter, 1)}%
                </li>
              )}
            </ul>
          )}
        </div>
      )}

      {/* Valuation — one line (2026-11-26 simplification): the board's
          one comparison metric, EV / fwd sales (NTM) against the
          name's OWN historical average EV/S, plus the fair-value
          range from the board's own two anchors (peer median +
          own-history average, multiple-implied — never an analyst
          target). The sector verdict and this same FV range are on
          the name's watchlist row; the tiles, peer table and second
          stamp that repeated them here are gone. The multiples are
          live — recomputed server-side from the live price over the
          stored fundamentals on every price poll. */}
      {/* Valuation — compact form (2026-12-09): EV/Fwd Sales (NTM)
          vs the name's own history average, signed % vs avg, and
          the two-anchor fair-value range. Same numbers as before,
          no added words. The dim line under it (2026-12-09 audit
          fix) names and dates the source behind those numbers —
          verified at build against the server computation: the
          forward multiple is EV (live cap + stored net debt) over
          NTM consensus revenue built from Yahoo Finance's
          earningsTrend estimates at the 8am/8pm refresh; the
          history average is quarter-end trailing EV/S from SEC
          EDGAR filings; the fair range inverts the peer-median and
          own-history anchors on that same NTM revenue. */}
      {hasVal && (
        <>
          <p className="mono mx-4 mt-3 text-sm font-semibold leading-snug">
            {isEtf ? (
              <>Fund — no single-company value</>
            ) : valGroup ? (
              <>
                {metricValue != null ? multFmt(metricValue) : "—"} {valGroup.metricLabel.replace(/^Price vs /, "")}
                {valGroup.metric === "bank" && <> · book {snap.priceBook != null ? multFmt(snap.priceBook) : "—"}</>}
                {valGroup.id === "memory" && snap.evEbitda != null && <> · {multFmt(snap.evEbitda)} operating profit</>}
                {valGroup.median != null && (
                  <>
                    {" "}· {valGroup.anchorLabel ? valGroup.anchorLabel.replace(/ middle value$/, " middle").toLowerCase() : "group middle"} {multFmt(valGroup.median)}
                    {vsMedianPct != null && (
                      <span className="text-[var(--dim)]">
                        {" "}({vsMedianPct < 0 ? "−" : "+"}{Math.abs(Math.round(vsMedianPct))}%)
                      </span>
                    )}
                  </>
                )}
                {valGroup.metric === "evSalesForward" && snap.evHistAvg != null && nowVsHistPct != null && (
                  <>
                    {" "}· {multFmt(snap.evSales)} past-year sales, its {histLabel} average {multFmt(snap.evHistAvg)}
                    <span className="text-[var(--dim)]">
                      {" "}({nowVsHistPct < 0 ? "−" : "+"}{Math.abs(Math.round(nowVsHistPct))}%)
                    </span>
                  </>
                )}
                {fv.low != null && fv.high != null && (
                  <>
                    {" "}· priced like {fv.peer != null && fv.hist != null ? "its group or its own past" : fv.peer != null ? "its group" : "its own past"}: ${fmt(fv.low, 0)}
                    {fmt(fv.high, 0) !== fmt(fv.low, 0) && <>–${fmt(fv.high, 0)}</>}
                  </>
                )}
              </>
            ) : (
              <>Value unavailable</>
            )}
          </p>
          {!isEtf && valGroup && (
            <p className="mono mx-4 mt-1 text-[11px] leading-snug text-[var(--dim)]">
              {valGroup.note ? `${valGroup.note} · ` : ""}
              {valGroup.metric === "evSalesForward"
                ? "Estimates: Yahoo · history: SEC · not a forecast: cheap stocks did no better in test #145"
                : valGroup.metric === "evEbitda"
                  ? "Past-year profit via Yahoo, incl. debt"
                  : "Estimates: Yahoo"}
              {snap.valuationAsOf && (
                <> · as of {shortDateMY(ET_KEY_FMT.format(new Date(snap.valuationAsOf)))}</>
              )}
            </p>
          )}
        </>
      )}

      {/* Peer bars — the group's own metric (2026-12-15 audit), this
          name + true peers + the MEDIAN bar (anchor median for the
          two-name EDA/software groups, labelled Anchor). Median, not
          mean: one outlier (PLTR in the old big-tech mean) must not
          move the bar for everyone. Construction labelled under the
          bars. */}
      {peerBars && peerMax > 0 && (
        <>
          <div className="mx-4 mt-3 space-y-1" role="img" aria-label={`${valGroup?.metricLabel ?? "Value"} versus ${valGroup?.label ?? "similar companies"}: ${peerBars.map((b) => `${b.ticker} ${multFmt(b.value)}`).join(", ")}.`}>
            {peerBars.map((b) => (
              <div key={b.ticker} className="flex items-center gap-2">
                <span className="mono w-12 shrink-0 text-[12px] font-bold" style={{ color: b.ticker === snap.ticker ? AMBER : b.ticker === "Median" || b.ticker === "Anchor" ? "var(--dim)" : "var(--text)" }}>
                  {b.ticker === "Median" ? "Middle" : b.ticker === "Anchor" ? "Comparison" : b.ticker}
                </span>
                <div className="h-3.5 min-w-0 flex-1 rounded-sm bg-[var(--surface2)]">
                  <div
                    className="h-full rounded-sm"
                    style={{
                      width: `${Math.max(2, (b.value / peerMax) * 100)}%`,
                      background: b.ticker === snap.ticker ? AMBER : b.ticker === "Median" || b.ticker === "Anchor" ? "var(--dim)" : EMA9C,
                    }}
                  />
                </div>
                <span className="mono w-12 shrink-0 text-right text-[12px] font-bold">{multFmt(b.value)}</span>
              </div>
            ))}
          </div>
          <p className="mono mx-4 mt-1.5 text-[11px] leading-snug text-[var(--dim)]">
            {valGroup?.anchorLabel
              ? `${valGroup.anchorLabel} (only 2 in group)`
              : `Group middle of ${peerBars.filter((b) => b.ticker !== "Median" && b.ticker !== "Anchor").map((b) => b.ticker).join(", ")}`}
          </p>
        </>
      )}

      {/* Scenario simulation — current Individual holdings only
          (server-gated on a live holdings read): beta paths vs QQQ
          moves as bars, each labelled with its QQQ move + implied
          price. Call tokens render only where a scenario call is
          logged for the name. The paths anchor to the DISPLAYED
          price (2026-12-10 re-anchor): the strip's overnight print
          while it shows one, the regular close when it shows the
          close — and the block is stamped with that basis
          (basisLabel: "as of overnight" / "as of close Dec 9" / …)
          so a stale-anchored simulation never reads as live. Bar
          colour is read against the anchor, the price the paths
          were computed from. */}
      {detail.scenarioSim && (
        <div className="mx-4 mt-4" aria-label={`${snap.ticker} scenarios versus QQQ, ${detail.scenarioSim.basisLabel}`}>
          <p className="mono mb-2 text-[11px] font-semibold text-[var(--dim)]">{detail.scenarioSim.basisLabel}</p>
          <div className="flex items-end gap-1.5">
            {detail.scenarioSim.paths.map((p) => {
              const prices = detail.scenarioSim!.paths.map((x) => x.price);
              const lo = Math.min(...prices);
              const hi = Math.max(...prices);
              const h = hi > lo ? 22 + ((p.price - lo) / (hi - lo)) * 46 : 40;
              return (
                <div key={p.qqqMove} className="flex min-w-0 flex-1 flex-col items-center gap-1">
                  <span className="mono text-[11px] font-bold">${fmt(p.price)}</span>
                  <div
                    className="w-full rounded-t-md"
                    style={{ height: `${h}px`, background: p.price >= detail.scenarioSim!.anchor ? UP : DOWN, opacity: 0.85 }}
                  />
                  <span className="mono whitespace-nowrap text-[10px] text-[var(--dim)]">
                    QQQ {p.qqqMove > 0 ? "+" : "−"}{Math.abs(p.qqqMove)}%
                  </span>
                </div>
              );
            })}
          </div>
          {(detail.scenarioSim.driver || detail.scenarioSim.overridePrices || detail.scenarioSim.checkpointLevel != null) && (
            <p className="mono mt-2 flex flex-wrap gap-x-2 text-[11px] font-semibold text-[var(--dim)]">
              {detail.scenarioSim.driver && <span>{detail.scenarioSim.driver}</span>}
              {detail.scenarioSim.overridePrices && (
                <span>· if the Fed turns easier → ${fmt(detail.scenarioSim.overridePrices[0] ?? null)}/${fmt(detail.scenarioSim.overridePrices[1] ?? null)}</span>
              )}
              {detail.scenarioSim.checkpointLevel != null && (
                <>
                  <span>· Monday close vs ${fmt(detail.scenarioSim.checkpointLevel)}</span>
                  <span>· Wednesday close after the Fed decision</span>
                </>
              )}
            </p>
          )}
        </div>
      )}

      {/* Levels list + permanent editor card are GONE (2026-12-09):
          the chart draws the zone bands/touches and the header
          states the position once. Editing survives behind this one
          button — the same editor, same fields, same Save. */}
      {capabilities.editableSettings && (
      <div className="mx-4 mt-4">
        <button
          type="button"
          onClick={() => setEditOpen(true)}
          className="min-h-11 rounded-full bg-[var(--surface)] px-4 text-sm font-semibold"
          aria-label="Edit levels"
        >
          Edit levels
        </button>
      </div>
      )}

      {capabilities.editableSettings && editOpen && (
        <div className="fixed inset-0 z-30 flex items-end justify-center bg-black/60 p-4 sm:items-center" role="dialog" aria-label="Edit position and levels">
          <div className="max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-[var(--surface)] p-4 pb-safe">
            <div className="flex items-center justify-between gap-2">
              <div className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Your position & levels</div>
              <button type="button" onClick={() => setEditOpen(false)} className="min-h-11 min-w-11 rounded-full bg-[var(--surface2)] text-base" aria-label="Close level editor">
                ✕
              </button>
            </div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <label className="block">
            <span className="text-xs text-[var(--dim)]">Shares held</span>
            <input
              aria-label="Shares held"
              inputMode="decimal"
              className="mono mt-1 min-h-11 w-full rounded-lg bg-[var(--surface2)] px-3 text-base"
              value={sharesText ?? (settings?.shares != null ? String(settings.shares) : "")}
              onChange={(e) => setSharesText(e.target.value)}
              placeholder="—"
            />
          </label>
          <label className="block">
            <span className="text-xs text-[var(--dim)]">Buy price $</span>
            <input
              aria-label="Buy price"
              inputMode="decimal"
              className="mono mt-1 min-h-11 w-full rounded-lg bg-[var(--surface2)] px-3 text-base"
              value={entryText ?? (settings?.entryPrice != null ? String(settings.entryPrice) : "")}
              onChange={(e) => setEntryText(e.target.value)}
              placeholder="—"
            />
          </label>
        </div>
        <div className="mt-3 space-y-2">
          {rows.map((l, i) => (
            <div key={i} className="flex items-center gap-2">
              <input
                aria-label={`Level ${i + 1} label`}
                className="min-h-11 min-w-0 flex-1 rounded-lg bg-[var(--surface2)] px-3 text-sm"
                value={l.label}
                onChange={(e) => setLevelRows(rows.map((r, j) => (j === i ? { ...r, label: e.target.value } : r)))}
              />
              <input
                aria-label={`Level ${i + 1} price`}
                inputMode="decimal"
                className="mono min-h-11 w-24 rounded-lg bg-[var(--surface2)] px-3 text-sm"
                value={String(l.price)}
                onChange={(e) => setLevelRows(rows.map((r, j) => (j === i ? { ...r, price: Number(e.target.value) || 0 } : r)))}
              />
              {l.priceHi != null && (
                <input
                  aria-label={`Level ${i + 1} zone high price`}
                  inputMode="decimal"
                  className="mono min-h-11 w-20 rounded-lg bg-[var(--surface2)] px-3 text-sm"
                  value={String(l.priceHi)}
                  onChange={(e) => setLevelRows(rows.map((r, j) => (j === i ? { ...r, priceHi: Number(e.target.value) || 0 } : r)))}
                />
              )}
              <select
                aria-label={`Level ${i + 1} kind`}
                className="min-h-11 rounded-lg bg-[var(--surface2)] px-2 text-sm"
                value={l.kind}
                onChange={(e) => setLevelRows(rows.map((r, j) => (j === i ? { ...r, kind: e.target.value } : r)))}
              >
                <option value="pivot">Middle price line</option>
                <option value="resistance">Price ceiling</option>
                <option value="support">Price floor</option>
                <option value="breakeven">Break-even</option>
                <option value="entry">Buy price</option>
                <option value="reference">Other level</option>
              </select>
              <button
                type="button"
                aria-label={`Remove level ${l.label}`}
                className="min-h-11 min-w-11 rounded-lg bg-[var(--surface2)]"
                onClick={() => setLevelRows(rows.filter((_, j) => j !== i))}
              >
                ✕
              </button>
            </div>
          ))}
        </div>
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            className="min-h-11 flex-1 rounded-full bg-[var(--surface2)] text-sm font-semibold"
            aria-label="Add a level"
            onClick={() => setLevelRows([...rows, { label: "New level", price: 0, kind: "reference" }])}
          >
            + Add level
          </button>
          <button
            type="button"
            className="min-h-11 flex-1 rounded-full text-sm font-bold text-black"
            style={{ background: AMBER }}
            aria-label="Save position and levels"
            disabled={saveMut.isPending}
            onClick={() => {
              const shares = sharesText != null ? (sharesText.trim() === "" ? null : Number(sharesText)) : (settings?.shares ?? null);
              const entry = entryText != null ? (entryText.trim() === "" ? null : Number(entryText)) : (settings?.entryPrice ?? null);
              saveMut.mutate({ shares: Number.isFinite(shares as number) ? shares : null, entryPrice: Number.isFinite(entry as number) ? entry : null, levels: rows.filter((r) => r.price > 0) });
            }}
          >
            {saveMut.isPending ? "Saving…" : saveMut.isSuccess ? "Saved ✓" : "Save"}
          </button>
        </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main board pieces
// ---------------------------------------------------------------------------
// ---------------------------------------------------------------------------
// Valuation vs sector — the sector multiple (peer-group median, served
// by the server) is the market's going rate for that kind of name; a
// name's cheap/rich read is its discount / premium to that rate.
// Every multiple carries its basis: the headline is the FORWARD EV
// read (enterprise value over next-twelve-months consensus revenue —
// EV counts debt, P/S hides it), stated against the name's OWN
// historical average EV/S, and the sector comparison runs on the
// identical basis as the headline — EV / fwd sales when the group
// has ≥3 reliable forward multiples, trailing EV/S for the whole
// group otherwise; no mixed-basis medians. ≥15% below = CHEAP,
// ≥15% above = RICH, between = IN LINE. Display math only — the
// multiples and the medians are the server's values, recomputed live
// from the latest price over the stored fundamentals on every poll,
// so this name, its peers and the sector median all sit on the same
// live basis.
// ---------------------------------------------------------------------------
function multFmt(v: number | null): string {
  return v == null ? "—" : `${fmt(v, v >= 100 ? 0 : 1)}×`;
}



// Fair value (Ani, 2026-11-13: "Add it — range: peer median +
// own-history average"). A RANGE, one end per anchor the board
// already trusts — never an analyst target (her standing rule:
// targets are never used). Each leg inverts the EV identity on the
// name's OWN stored fundamentals: implied EV = anchor multiple ×
// NTM consensus revenue, implied price = (implied EV − net debt) ÷
// shares outstanding. The peer leg's anchor is the peer group's
// median EV / fwd sales (NTM); the history leg's anchor is the
// name's own historical average EV/S, applied to its
// PAST-YEAR revenue, the basis that average was measured on
// (2026-12-30: on next-year revenue it priced a fast grower far
// above its own history). A leg is null when any input is
// missing or the implied price is not positive — the range then
// rests on the surviving leg alone, and with no legs it is n/a,
// never a swapped-in different-basis figure. Display math only:
// every input is a served field, and the peer median moves live
// with the peers' prices exactly like the verdict above.
function fairValueOf(
  s: {
    revenueForward: number | null;
    totalRevenue: number | null;
    netDebt: number | null;
    sharesOutstanding: number | null;
    marketCap: number | null;
    price: number | null;
    evHistAvg: number | null;
  },
  group: PeerGroup | null,
): { peer: number | null; hist: number | null; low: number | null; high: number | null } {
  const shares = s.sharesOutstanding ?? (s.marketCap != null && s.price != null && s.price > 0 ? s.marketCap / s.price : null);
  const implied = (mult: number | null, revenue: number | null): number | null => {
    if (mult == null || mult <= 0) return null;
    if (revenue == null || revenue <= 0) return null;
    if (s.netDebt == null || shares == null || shares <= 0) return null;
    const v = (mult * revenue - s.netDebt) / shares;
    return v > 0 ? Math.round(v * 100) / 100 : null;
  };
  const peer = implied(group?.medianEvSalesForward ?? null, s.revenueForward);
  const hist = implied(s.evHistAvg, s.totalRevenue);
  const legs = [peer, hist].filter((v): v is number => v != null);
  return {
    peer,
    hist,
    low: legs.length ? Math.min(...legs) : null,
    high: legs.length ? Math.max(...legs) : null,
  };
}

// The own-history window label for the average EV/S: "3-yr" when the
// full 12 quarters stand behind it, else the actual span.
function histWindowLabel(quarters: number | null): string {
  if (quarters == null) return "3-year";
  if (quarters >= 11) return "3-year";
  const yrs = Math.round((quarters / 4) * 10) / 10;
  return `${Number.isInteger(yrs) ? yrs.toFixed(0) : yrs}-year`;
}

// ---------------------------------------------------------------------------
// The ONE price (Ani, 2026-12-06: "i dont want to see wording like
// premarket or overnight. the price should always be the live
// price"). Every price on the board and in the detail view resolves
// through here — the same resolution the server's decision strip
// uses: the live regular price while the market is open; in an
// extended session that session's trade (pre-market / after-hours
// from the stored ext fields; overnight from the price writer
// file's read, carried in the same fields) — accepted only when the
// stored session IS the live one, so a finished session's figure
// can never linger; otherwise the last regular close. The result is
// shown as THE price, unlabelled — no session tag, no second line.
// `pctVsPrev` is the day % against the prior close (for an extended
// print: its move vs the regular close compounded over the day's).
// `aged` is the wordless staleness signal: an overnight writer read
// older than ~40 minutes in the live session, or no session live
// (the price is the last close) — the caller renders the price
// muted, exactly the aged treatment the old extended line used.
// Decisions still run off the regular close server-side; this is
// display resolution only.
// ---------------------------------------------------------------------------
// Overnight freshness (Ani, 2026-12-06): a writer read older than
// ~40 minutes while the overnight session is live is shown aged —
// muted, never labelled.
const OVERNIGHT_STALE_MS = 40 * 60 * 1000;
type LivePrice = { price: number; pctVsPrev: number | null; aged: boolean };
function livePriceOf(snap: Snap): LivePrice | null {
  const state = marketState();
  if (state === "Open") {
    return snap.price != null ? { price: snap.price, pctVsPrev: snap.changePercent, aged: false } : null;
  }
  const ext = liveExtPrint(snap);
  if (ext) {
    const aged = ext.label === "Overnight" && Date.now() - ext.readMs > OVERNIGHT_STALE_MS;
    let pctVsPrev: number | null;
    if (snap.prevClose != null && snap.prevClose > 0) pctVsPrev = (ext.price / snap.prevClose - 1) * 100;
    else if (snap.changePercent != null && snap.extChangePercent != null)
      pctVsPrev = ((1 + snap.changePercent / 100) * (1 + snap.extChangePercent / 100) - 1) * 100;
    else pctVsPrev = snap.extChangePercent ?? snap.changePercent;
    return { price: ext.price, pctVsPrev, aged };
  }
  // No session live, or the live session has no print for this name
  // yet: the freshest price is the last regular close — muted.
  return snap.price != null ? { price: snap.price, pctVsPrev: snap.changePercent, aged: true } : null;
}

// ---------------------------------------------------------------------------
// Live decision strip (2026-12-06, Ani: "ensure the dashboard works
// like live decisions can be made on it") — held names only, above
// the chart. Trimmed 2026-12-09 (Ani: the detail view carried too
// much text restating the chart): the strip now carries ONLY what
// the chart does not say — the classification chip itself (the
// server's trim_context.py verdict off the same live price the
// chart's live line draws; see buildDecisionStrip server-side), an
// armed risk-transfer step when one exists, and the ATR-scaled
// 1-day range. The operative support / strength zones, their
// ranges, touch counts, quality and the price's position against
// them are drawn ON the chart as labelled bands against the live
// price line, so they are no longer repeated here in words. The
// computation is unchanged — a confirmed-close break is stated as
// information only since test #142 (2026-12-29), never a trim; an aged price (an
// overnight read older than ~40 min in the live session) mutes the
// strip as before — visual only, never a word.
// ---------------------------------------------------------------------------
// Decision chip label + color, one definition for the detail strip
// and the board chip (Ani, 2026-12-25 action colors: TRIM orange,
// WAIT yellow — see compose/action-colors.ts).
function decisionChipOf(classification: DecisionStripData["classification"]): { label: string; bg: string; fg: string } {
  // A confirmed-close break is information only since test #142
  // (2026-12-29) — even a stale snapshot carrying the old
  // classification renders WAIT, with the break stated as context
  // beside the chip (brokenCloseLine), never as a trim call.
  const label =
    classification === "TRIM_INTO_STRENGTH"
      ? "TRIM INTO STRENGTH"
      : "WAIT";
  const style = actionPillStyle(label);
  return { label, bg: style.background, fg: style.color };
}

// The confirmed-close break, stated plainly as information: what
// closed where. No verb, no instruction — the chip carries the call.
function brokenCloseLine(strip: DecisionStripData): string | null {
  const b = strip.brokenClose;
  if (!b) return null;
  return `Closed at $${fmt(b.close)}, below the $${fmt(b.lo)}–$${fmt(b.hi)} price floor — information only, no trim`;
}

// Why the chip says trim, and what stands behind it. Zones failed their
// placebo tests (#39, #40) and no test covers this trim, so it says so,
// as the buy pill does ("WAIT · Not proven").
function trimWhy(strip: DecisionStripData): string | null {
  const z = strip.strength;
  if (strip.classification !== "TRIM_INTO_STRENGTH" || !z) return null;
  return `Price is ${z.state === "inside" ? "in" : "above"} its ceiling $${fmt(z.lo)}–$${fmt(z.hi)} · not proven: no test shows that trimming here helps`;
}

function DecisionStrip({ strip }: { strip: DecisionStripData }) {
  const chip = decisionChipOf(strip.classification);
  const readMs = strip.priceAt ? Date.parse(strip.priceAt) : NaN;
  const aged = strip.priceSession === "Overnight" && Number.isFinite(readMs) && Date.now() - readMs > OVERNIGHT_STALE_MS;
  return (
    <div
      className={`mono mx-4 mt-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[13px] font-semibold ${aged ? "opacity-55" : ""}`}
      aria-label={`Live decision: ${chip.label}`}
    >
      <span className="rounded-full px-2.5 py-1 text-xs font-bold" style={{ background: chip.bg, color: chip.fg }}>
        {chip.label}
      </span>
      {strip.transfer && (
        <span style={{ color: ACTION_INK.trim }}>
          → {strip.transfer.dest} {strip.transfer.pct}%
        </span>
      )}
      <span className="text-[var(--dim)]">
        Usual daily swing ${fmt(strip.atr14)} ({((strip.atr14 / strip.price) * 100).toFixed(1)}%)
      </span>
      {trimWhy(strip) && <span className="block w-full text-[12px] font-semibold text-[var(--dim)]">{trimWhy(strip)}</span>}
      {brokenCloseLine(strip) && (
        <span className="block w-full text-[12px] font-semibold text-[var(--dim)]">{brokenCloseLine(strip)}</span>
      )}
      <AnalystLine strip={strip} />
    </div>
  );
}


// Delta risk analyst (live rule, adopted 2026-12-13): minimal state line
// on held names + floating CONVERT card. One shared render, both surfaces.
function analystLabel(a: NonNullable<DecisionStripData["analyst"]>): string {
  const score = a.combinedScore != null ? ` · signals ${a.combinedScore >= 0.3 ? "line up" : a.combinedScore <= -0.3 ? "conflict" : "mixed"}` : "";
  if (a.state === "CONVERT" && a.best)
    return `SELL PUTS INSTEAD: ${a.best.expiryDays}-day puts, strike ${Math.abs(a.best.strikeDistPct)}% below price, on ${a.best.sleevePct}% of the position${score}`;
  const dist = a.distToTriggerPp != null && a.distToTriggerPp > 0 ? `needs to rise ${a.distToTriggerPp.toFixed(1)}% more above its price floor` : "far enough above its price floor";
  const ret = a.ret5Pct != null ? ` · ${a.ret5Pct >= 0 ? "+" : ""}${a.ret5Pct.toFixed(1)}% in 5 days` : "";
  return `Sell-puts-instead watch · ${dist}${ret}${score}`;
}
function AnalystLine({ strip }: { strip: DecisionStripData }) {
  const a = strip.analyst;
  if (!a) return null;
  const hot = a.state === "CONVERT";
  return (
    <span className="mono mt-0.5 block text-[12px] font-bold" style={{ color: hot ? ACTION_INK.trim : "var(--dim)" }}>
      {analystLabel(a)}
    </span>
  );
}
function ConvertCard({ dash, onOpen }: { dash: Dash; onOpen: (t: string) => void }) {
  const rows = Object.entries(dash.decisionStrips).filter(([, s]) => s.analyst?.state === "CONVERT");
  if (rows.length === 0) return null;
  return (
    <div className="fixed inset-x-3 bottom-3 z-50 mx-auto max-w-md rounded-2xl p-3 shadow-2xl" style={ACTION_COLORS.trim} role="alert">
      {rows.map(([t, s]) => (
        <button key={t} type="button" onClick={() => onOpen(t)} className="mono block w-full text-left text-sm font-bold">
          SELL PUTS INSTEAD on {t} at ${fmt(s.analyst?.price ?? s.price)} — {s.analyst ? analystLabel(s.analyst).replace(/^SELL PUTS INSTEAD: /, "") : ""}
          {s.analyst?.best?.premiumMidPctSpot != null && s.analyst.price != null
            ? ` · estimated premium ~$${fmt((s.analyst.best.premiumMidPctSpot / 100) * s.analyst.price)}` : ""}
        </button>
      ))}
    </div>
  );
}

// Board decision chip: the detail strip's classification, compressed
// to one short line on the main board's held-name rows/cards — driven
// by the SAME server-computed strip (getDashboard's decisionStrips,
// the one buildDecisionStrip computation), so the chip and the detail
// strip can never disagree, and it re-renders on the board's own
// price-poll invalidations (the 90-second refreshPrices poll that
// moves the live price). Non-held names have no decisionStrips entry
// and render nothing.
// Main-board decision chip (Ani, 2026-12-06 wording purge: the board
// is glance-only — depth lives in the detail view's full strip). The
// chip carries ONLY the classification word and the armed
// LIVE risk-transfer step when one exists ("→ ORCL 15%"; a
// trim-to-cash arm is a hold and never suffixes — 2026-12-29).
// No session tag (2026-12-06 one-price rule); an aged overnight read
// behind the strip's price mutes the chip exactly as the detail
// strip mutes. The support distance / zone state that used to ride
// here remains on the detail view's strip, unchanged.
function DecisionChip({ strip }: { strip: DecisionStripData }) {
  const chip = decisionChipOf(strip.classification);
  const readMs = strip.priceAt ? Date.parse(strip.priceAt) : NaN;
  const aged = strip.priceSession === "Overnight" && Number.isFinite(readMs) && Date.now() - readMs > OVERNIGHT_STALE_MS;
  return (
    <span className={`mono mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs font-semibold ${aged ? "opacity-55" : ""}`}>
      <span className="rounded-full px-2 py-0.5 text-[11px] font-bold" style={{ background: chip.bg, color: chip.fg }}>
        {chip.label}
      </span>
      {strip.transfer && (
        <span style={{ color: ACTION_INK.trim }}>
          → {strip.transfer.dest} {strip.transfer.pct}%
        </span>
      )}
      {strip.classification === "TRIM_INTO_STRENGTH" && <span className="text-[11px] text-[var(--dim)]">Not proven</span>}
      {brokenCloseLine(strip) && (
        <span className="w-full text-[11px] font-semibold text-[var(--dim)]">{brokenCloseLine(strip)}</span>
      )}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Status pill (Ani, 2026-12-06: "will you be having a status indicator
// that matches the alerts?") — ONE pill at the very top of the main
// board, above the donut. Its state is composed server-side from the
// alert system's own state files (getDashboard's statusPill), so it
// can never disagree with an alert: an armed transfer in the
// attention colour, a VWAP extension the hook fired today, or the
// calm "Wait" default. (Drawdown brake removed by Ani 2026-12-14.) A state whose source
// file is older than today renders muted with its date — never as
// live. It rides the same getDashboard payload the board's 90-second
// poll invalidates.
// ---------------------------------------------------------------------------
type StatusPillData = Dash["statusPill"];

function StatusPill({ pill }: { pill: StatusPillData }) {
  // The pill's own word picks the color, as on every other pill: "Hold"
  // and "Watch" are neutral, only "Move" is trim orange (2026-12-30).
  const style = actionPillStyle(pill.label);
  return (
    <div className="flex justify-center" role="status" aria-label={`Status: ${pill.label}${pill.stale && pill.asOf ? `, as of ${monDay(pill.asOf)}` : ""}`}>
      <span
        className={`mono inline-flex items-center gap-2 rounded-full px-4 py-2 text-base font-bold ${pill.stale ? "opacity-70" : ""}`}
        style={style}
      >
        {pill.label}
        {pill.stale && pill.asOf && <span className="text-xs font-semibold">· {monDay(pill.asOf)}</span>}
      </span>
    </div>
  );
}

// Slice colours: the board's own chart palette; QQQ slice muted grey.
const ROTATION_COLORS = ["var(--accent)", "#4cc3ff", "#2fbf71", "#9b8ec4", "#ff4d9d"];
function rotationPctLabel(p: number): string {
  return p < 0.1 ? "<0.1%" : `${p.toFixed(1)}%`;
}

// ---------------------------------------------------------------------------
// Rotation donut (Ani, 2026-12-13 — OVERRIDES the 2026-12-07 holdings
// donut): #72 ROTATION ONLY. Slices are the rotation's basket/regime
// allocation from the strategy track's recorded stance
// (buildRotationDonut: risk-off = 100% QQQ; risk-on = leader basket
// at w vs QQQ at 1-w). Holdings and buy candidates are NEVER slices.
// Center label = regime + basket; legend = slice + %; the as-of date
// of the track stance rides in the header so staleness is visible.
// ---------------------------------------------------------------------------
function RotationPanel({ dash, onOpen }: { dash: Dash; onOpen: (t: string) => void }) {
  const donut = buildRotationDonut({ track: dash.strategyTrack, basketLabel: dash.rotation?.basketLabel ?? null });
  if (!donut) return null;
  const R = 54;
  const C = 2 * Math.PI * R;
  let acc = 0;
  const arcs = donut.slices.map((seg, i) => {
    const start = acc;
    acc += seg.pct / 100;
    return { seg, i, start, frac: seg.pct / 100 };
  });
  const colorOf = (label: string, i: number) =>
    label === "QQQ" ? "#93a1b0" : (ROTATION_COLORS[i % ROTATION_COLORS.length] ?? "var(--accent)");
  const summary = donut.slices.map((x) => `${x.label} ${rotationPctLabel(x.pct)}`).join(", ");
  return (
    <section data-board-section="rotation" className="flex h-full w-fit max-w-full shrink-0 flex-col rounded-2xl bg-[var(--surface)] p-4" aria-label={`Rotation plan — ${donut.regime === "RISK-ON" ? "market strong, rotation on" : "market weak, rotation paused"}, ${summary}`}>
      <div className="flex items-baseline gap-2">
        <div className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Rotation plan</div>
        {donut.asOf && <span className="mono text-xs font-semibold text-[var(--dim)]">{monDay(donut.asOf)}</span>}
      </div>
      <div className="mt-3 flex items-center gap-4">
        <div className="relative shrink-0">
          <svg width="124" height="124" viewBox="0 0 132 132" role="img" aria-label={`Rotation plan allocation: ${summary}`} className="shrink-0">
            <g transform="rotate(-90 66 66)">
              {arcs.map(({ seg, i, start, frac }) => {
                const len = Math.max(0, frac * C - (donut.slices.length > 1 ? 2 : 0));
                return (
                  <circle
                    key={seg.label}
                    cx="66"
                    cy="66"
                    r={R}
                    fill="none"
                    stroke={colorOf(seg.label, i)}
                    strokeWidth="24"
                    strokeDasharray={`${len} ${C - len}`}
                    strokeDashoffset={-start * C}
                  />
                );
              })}
            </g>
          </svg>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-0.5 text-center" style={{ lineHeight: 1.15 }}>
            <span className="mono block text-[11px] font-bold" style={{ color: donut.regime === "RISK-ON" ? UP : DOWN, lineHeight: 1.15 }}>
              {donut.regime === "RISK-ON" ? "Market strong" : "Market weak"}
            </span>
            <span className="mono block text-sm font-bold" style={{ lineHeight: 1.15 }}>{donut.basket}</span>
          </div>
        </div>
        <div className="min-w-0 space-y-1">
          {donut.slices.map((seg, i) => {
            const row = (
              <>
                <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: colorOf(seg.label, i) }} aria-hidden="true" />
                <span className="mono text-sm font-bold">{seg.label}</span>
                <span className="mono text-sm font-semibold">{rotationPctLabel(seg.pct)}</span>
              </>
            );
            return seg.ticker ? (
              <button
                key={seg.label}
                type="button"
                onClick={() => onOpen(seg.ticker!)}
                className="flex min-h-11 w-full items-center gap-2 rounded-lg px-1 py-1 text-left"
                aria-label={`${seg.label} — ${rotationPctLabel(seg.pct)} of the rotation plan. Open chart`}
              >
                {row}
              </button>
            ) : (
              <div key={seg.label} className="flex min-h-11 items-center gap-2 px-1 py-1">
                {row}
              </div>
            );
          })}
        </div>
      </div>
      <div className="mono mt-auto pt-3 text-xs font-semibold text-[var(--dim)]">
        {donut.regime === "RISK-ON" ? "Rotation on" : "Rotation paused"} · {donut.basket}
        {donut.asOf ? ` · as of ${monDay(donut.asOf)}` : ""}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Positions FIRST (Ani, 2026-12-13): current positions are the most
// important thing on the board — one row per held name (decision-strip
// set, QQQ benchmark excluded, IRE folded as a tag on IREN), decision
// readable in <5s: ticker + Desk grade, live price + day %, the
// decision chip (classification + armed transfer), and distance to
// the operative support zone in ATR and % (or "in support" with the
// zone). Order: actionable first (strength trim, armed transfer),
// then closest to support (distAtr asc), then
// ticker. Aged overnight reads mute exactly as elsewhere.
// ---------------------------------------------------------------------------
function PositionsPanel({ dash, byTicker, onOpen }: { dash: Dash; byTicker: Map<string, Snap>; onOpen: (t: string) => void }) {
  // Actual holdings only (dash.positions from position_details);
  // decision strips only decorate rows — stale strip/settings names
  // (CRWV/TSLL/RKLB/NXT) can never become positions.
  const rows = (dash.positions ?? [])
    .map((pos) => ({ ticker: pos.ticker, pos, strip: dash.decisionStrips[pos.ticker] ?? null }))
    .sort((a, b) => {
      // Actionable first: strength trim, armed transfer. A
      // confirmed-close break is information only (test #142) and
      // never outranks a real action.
      const rank = (x: typeof a) =>
        x.strip?.classification === "TRIM_INTO_STRENGTH" ? 0
        : x.strip?.transfer ? 1 : 2;
      return rank(a) - rank(b)
        || (a.strip?.distAtr ?? Infinity) - (b.strip?.distAtr ?? Infinity)
        || a.ticker.localeCompare(b.ticker);
    });
  // Heading ALWAYS renders (2026-12-13 desktop regression: empty
  // positions hid the panel, Best buys looked first, no heading).
  return (
    <section data-board-section="positions" className="order-1 rounded-2xl bg-[var(--surface)] p-4" aria-label="Positions">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Positions</h2>
        <StatusPill pill={dash.statusPill} />
      </div>
      <div className="mt-2 divide-y divide-[var(--border)]">
        {rows.length === 0 && <p className="py-2 text-sm text-[var(--dim)]">No positions</p>}
        {rows.map(({ ticker, pos, strip }) => {
          const snap = byTicker.get(ticker);
          const lp = snap ? livePriceOf(snap) : null;
          const grade = dash.desk?.grades[ticker];
          const sup = strip?.support ?? null;
          const dist = !sup
            ? null
            : sup.state === "inside"
              ? `in its price floor $${fmt(sup.lo)}–${fmt(sup.hi)}`
              : `price floor $${fmt(sup.lo)}–${fmt(sup.hi)} · ${strip?.distPct != null ? `${strip.distPct.toFixed(1)}% ${sup.state === "below" ? "above the price: it fell through" : "below the price"}` : ""}${strip?.distAtr != null && strip.distAtr >= 0.05 ? ` (${strip.distAtr.toFixed(1)}× its usual daily swing)` : ""}`;
          // A held name outside the board universe (ASTS sold puts)
          // has no detail view: its row is information only, never a
          // button into a "No data yet" page Refresh cannot fix.
          const rowInner = (
            <>
              <span className="min-w-0 flex-1">
                <span className="mono text-base font-bold">
                  {ticker}
                  {grade && <span className="ml-1.5 text-[13px]" style={{ color: grade === "A" || grade === "A+" ? UP : "var(--dim)" }}>{grade}</span>}
                  {ticker === "IREN" && dash.ireShares != null && (
                    <span className="ml-1.5 text-[12px] font-semibold text-[var(--dim)]">IRE {dash.ireShares.toLocaleString("en-US")} shares</span>
                  )}
                </span>
                {pos.contracts != null
                  ? <span className="mono mt-0.5 block text-[12px] font-semibold text-[var(--dim)]">sold {pos.contracts} put contracts at ${pos.strike} strike{pos.expiry ? ` · ${pos.expiry}` : ""}</span>
                  : strip && <><DecisionChip strip={strip} /><AnalystLine strip={strip} /></>}
                {dist && <span className="mono mt-0.5 block text-[12px] font-semibold text-[var(--dim)]">{dist}</span>}
              </span>
              <span className={`mono shrink-0 text-right ${lp?.aged ? "opacity-55" : ""}`}>
                <span className="block text-base font-bold">${fmt(lp?.price ?? strip?.price ?? pos.close)}</span>
                <span className="block text-[13px] font-bold" style={{ color: dirColor(lp?.pctVsPrev ?? snap?.changePercent) }}>
                  {pct(lp?.pctVsPrev ?? snap?.changePercent)}
                </span>
              </span>
              {snap && <span className="shrink-0 text-lg text-[var(--dim)]" aria-hidden="true">›</span>}
            </>
          );
          return snap ? (
            <button
              key={ticker}
              type="button"
              onClick={() => onOpen(ticker)}
              className="flex min-h-[56px] w-full items-center gap-3 py-2.5 text-left"
              aria-label={`${ticker}${grade ? `, Desk ${grade}` : ""} — open chart`}
            >
              {rowInner}
            </button>
          ) : (
            <div key={ticker} className="flex min-h-[56px] w-full items-center gap-3 py-2.5 text-left">
              {rowInner}
            </div>
          );
        })}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Best buys (Ani, 2026-12-13; ranking changed 2026-12-25 to newest
// upgrades first): rotation candidates directly after positions —
// Desk A/A+ buy candidates (eligibility/state/blockers composed
// server-side, unchanged), ranked by rankBuyCandidates (upgrade
// date into current grade, newest first; then grade, conviction,
// |distance to trigger|, catalyst proximity). Top 5 by default so
// mobile needs no deep scroll; "All N" expands. Row = rank, ticker
// + grade, upgrade date when recorded, price + day %, trigger +
// signed distance (✓ = confirmed on a close), the blocker pill, a
// material 5-session price drop when the grade and price disagree,
// and a near earnings catalyst (≤14d) when dated. Since Test #143
// failed (2026-12-29) the pill is always WAIT · Not proven — the
// panel is an A/A+ watchlist, not a buy list, until the rule passes
// a registered backtest.
// Candidates are never donut slices — the donut above is #72
// allocation only.
// ---------------------------------------------------------------------------
function BestBuysPanel({ dash, byTicker, onOpen }: { dash: Dash; byTicker: Map<string, Snap>; onOpen: (t: string) => void }) {
  const [showAll, setShowAll] = useState(false);
  const conviction = new Map((dash.grades?.dailyGrades ?? []).map((g) => [g.ticker, g.conviction]));
  const catalystDays = new Map(dash.earnings.map((e) => [e.ticker, e.daysAway]));
  const earningsDate = new Map(dash.earnings.map((e) => [e.ticker, e.eventDate]));
  const upgradeDates = lastUpgradeDates(dash.buyCandidates, dash.desk?.lastChanges);
  const ranked = rankBuyCandidates(dash.buyCandidates, conviction, catalystDays, upgradeDates);
  if (ranked.length === 0) return null;
  const shown = showAll ? ranked : ranked.slice(0, 5);
  return (
    <section data-board-section="best-buys" className="order-2 rounded-2xl bg-[var(--surface)] p-4" aria-label="Best buys">
      <div className="flex items-baseline gap-2">
        <h2 className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Best buys</h2>
        {dash.desk?.deskAsOf && <span className="mono text-xs font-semibold text-[var(--dim)]">Grades as of {monDay(dash.desk.deskAsOf)}</span>}
      </div>
      <p className="mono mt-1 text-[12px] font-semibold leading-snug text-[var(--dim)]">
        A/A+ is a business/value grade, not a buy signal. No BUY until this rule passes a backtest.
      </p>
      <div className="mt-2 divide-y divide-[var(--border)]">
        {shown.map((c, i) => {
          const days = catalystDays.get(c.ticker);
          const erDate = earningsDate.get(c.ticker);
          const upgraded = upgradeDates.get(c.ticker);
          // Same live-price resolution as every other board row
          // (livePriceOf): the candidate payload's price is the
          // regular close, so after hours this panel showed the
          // close while the watchlist showed the extended print
          // (SNDK $82.25 vs $80.78 overnight, 2026-12-15 audit).
          // Display price / day % / trigger distance / under-trigger
          // all read the live price; eligibility, state, blockers
          // and ranking stay server-composed off closes.
          const snap = byTicker.get(c.ticker);
          const lp = snap ? livePriceOf(snap) : null;
          const dispPrice = lp?.price ?? c.price;
          const dispPct = lp?.pctVsPrev ?? c.changePercent;
          const dispDistPct = dispPrice > 0 ? Math.round(((c.triggerPrice - dispPrice) / dispPrice) * 1000) / 10 : c.distPct;
          const dispBelow = c.confirmed && dispPrice < c.triggerPrice;
          return (
            <button
              key={c.ticker}
              type="button"
              onClick={() => onOpen(c.ticker)}
              className="flex min-h-[56px] w-full items-center gap-3 py-2.5 text-left"
              aria-label={`${c.ticker}, grade ${c.grade}, ${c.state === "buy" ? "buy" : `waiting: ${c.blockers.join(", ")}`} — open chart`}
            >
              <span className="mono w-5 shrink-0 text-[13px] font-bold text-[var(--dim)]">{i + 1}</span>
              <span className="min-w-0 flex-1">
                <span className="mono text-base font-bold">
                  {c.ticker}
                  <span className="ml-1.5 text-[13px]" style={{ color: UP }}>{c.grade}</span>
                </span>
                <span className="mono mt-0.5 block text-[12px] font-semibold text-[var(--dim)]">
                  {upgraded ? `upgraded ${monDay(upgraded)} · ` : ""}{buyTriggerLine({ confirmed: c.confirmed, triggerPrice: c.triggerPrice, dispPrice, dispDistPct, belowTrigger: dispBelow, notProven: c.blockers.some((b) => b.startsWith("Not proven")) })}
                  {days != null && days <= 14 && erDate ? ` · earnings ${monDay(erDate)} (${days} day${days === 1 ? "" : "s"})` : ""}
                </span>
                {c.ret5d != null && (c.ret5d <= -5 || c.downStreak >= 3) && (
                  <span className="mono mt-0.5 block text-[12px] font-bold" style={{ color: DOWN }}>
                    Price dropping: {c.ret5d.toFixed(1)}% in 5 sessions{c.downStreak >= 2 ? ` · ${c.downStreak} straight down closes` : ""}
                  </span>
                )}
              </span>
              <span className={`mono shrink-0 text-right ${lp?.aged ? "opacity-55" : ""}`}>
                <span className="block text-base font-bold">${fmt(dispPrice)}</span>
                <span className="block text-[13px] font-bold" style={{ color: dirColor(dispPct) }}>{pct(dispPct)}</span>
              </span>
              <span
                className="mono w-[110px] shrink-0 rounded-lg px-2 py-1.5 text-center text-[12px] font-bold leading-tight"
                style={c.state === "buy" ? ACTION_COLORS.buy : ACTION_COLORS.wait}
              >
                {buyPillText(c.state, c.blockers)}
              </span>
            </button>
          );
        })}
      </div>
      {ranked.length > 5 && (
        <button
          type="button"
          onClick={() => setShowAll((v) => !v)}
          className="mono mt-2 min-h-11 w-full rounded-xl bg-[var(--surface2)] px-3 text-sm font-bold"
          aria-expanded={showAll}
        >
          {showAll ? "Top 5" : `All ${ranked.length}`}
        </button>
      )}
    </section>
  );
}

// ---------------------------------------------------------------------------
// Strategy surface — the live system of record is test #72, the
// subsector rotation (Builders / Chips / Memory chosen daily by
// trailing-20d strength behind the regime gate; risk-off = QQQ),
// adopted by Ani on 2026-11-12 and run forward from the Nov 13, 2026
// session on the challenger paper track (the track was promoted
// 2026-11-09 under test #35 vol-scaled and ran #33 plain hybrid on
// Nov 12 — one continuous track across the switches). The track's
// state is read verbatim from its status.json / ledger.csv (the
// dashboard never computes the strategy). Live-strategy-only
// (2026-11-25): the #33 comparator / parallel track, the H3
// benchmark line and the C5-V3 track are not shown anywhere on the
// board. The only grades on the board are the Desk's
// (DeskGradesSection below) — no local grades are displayed anywhere.
// ---------------------------------------------------------------------------
// The #72 rotation groups (test #72's baskets, verified against the
// test's own results file): Builders is the old #33 basket.


// Today — what changed today and nothing else, in a few short lines.
// Every line is omitted when its data does not exist; the whole panel
// disappears when there is nothing to say. Server-composed (see the
// `today` payload) from the Desk tracker, the live track state and the
// IREN settings. Desk grades only — no local grade changes here.
// Grade crossings a grading-RULE change caused (today.ruleChanges)
// are merged into the change chips and labelled "rule change", so
// they never read as market upgrades.
function TodayPanel({ today, asOf }: { today: Today; asOf: string | null }) {
  // Grade-change chips, with rule-change crossings merged in and
  // labelled (never as bare market upgrades). Regime/position lines
  // are gone from here (2026-12-13 dedup): regime lives on the #72
  // donut, positions lead the board. No chips = no panel.
  const chips: { ticker: string; from: string; to: string; rule: boolean; note: string | null; why: string | null }[] = [
    ...today.deskChanges.map((c) => {
      const rc = today.ruleChanges.find((r) => r.ticker === c.ticker && r.from === c.from && r.to === c.to) ?? null;
      return {
        ticker: c.ticker,
        from: c.from,
        to: c.to,
        rule: rc != null,
        note: rc?.note ?? null,
        // Rule-change crossings explain themselves; market moves
        // carry the factor(s) that changed (Ani, 2026-12-22).
        why: rc != null ? "grading rule changed" : displayGradeChangeWhy(c.why),
      };
    }),
    ...today.ruleChanges
      .filter((c) => !today.deskChanges.some((d) => d.ticker === c.ticker && d.from === c.from && d.to === c.to))
      .map((c) => ({ ticker: c.ticker, from: c.from, to: c.to, rule: true, note: c.note, why: "grading rule changed" })),
  ];
  if (chips.length === 0) return null;
  return (
    <section
      data-board-section="today"
      className="order-3 rounded-2xl bg-[var(--surface)] p-4"
      style={{ border: "1.5px solid var(--accent)", boxShadow: "0 0 0 1px color-mix(in srgb, var(--accent) 25%, transparent)" }}
      aria-label="Latest grade changes"
    >
      {/* Dated, never "Today": these are the last run's changes, and they
          stayed under "Today" the next day and over a weekend. */}
      <div className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Grade changes{asOf ? ` · ${monDay(asOf)}` : ""}</div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {chips.map((c) => (
          <span
            key={c.ticker}
            className="mono rounded-full bg-[var(--surface2)] px-2.5 py-1 text-[13px] font-semibold"
            aria-label={
              c.rule
                ? `${c.ticker} ${c.from} to ${c.to} — rule change (${c.note ?? "grading rule change"}), not a market upgrade`
                : c.why
                  ? `${c.ticker} ${c.from} to ${c.to} — ${c.why}`
                  : `${c.ticker} ${c.from} to ${c.to}`
            }
          >
            {c.ticker} {c.from} → {c.to}
            {c.why && <span className="font-normal text-[var(--dim)]"> — {c.why}</span>}
            {c.rule && <span className="text-[var(--accent)]"> · rule change</span>}
          </span>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// "Now" — the ACTION QUEUE (Ani, 2026-12-06: the old "What to do now"
// panel becomes a queue that exists only when something is
// actionable). The server composes the rows per serve from the live
// action states (getDashboard's actionQueue — live armed transfers,
// decision-strip TRIM classifications, the VWAP hook's fired-today
// state, the destination hook's at-support fire, earnings-eve
// decisions), priority-ordered and capped at 5. Each row is exactly
// verb chip + ticker + the one essential number/label — no
// sentences, no explanations, no timestamps. When the queue is
// empty this section is NOT rendered at all: no heading, no filler
// text, no placeholder. Its absence is the signal.
// ---------------------------------------------------------------------------
function VerbChip({ verb }: { verb: string }) {
  return (
    <span
      className="mono w-[86px] shrink-0 self-start rounded-lg px-2 py-1.5 text-center text-[13px] font-bold leading-tight"
      style={actionPillStyle(verb)}
    >
      {verb}
    </span>
  );
}

function ActionQueue({ dash, onOpen }: { dash: Dash; onOpen: (t: string) => void }) {
  if (dash.actionQueue.length === 0) return null;
  return (
    <section data-board-section="now" className="order-4 rounded-2xl bg-[var(--surface)] p-4" aria-label="Now — action queue">
      <div className="text-lg font-bold">Now</div>
      <div className="mt-3 space-y-2">
        {dash.actionQueue.map((r) => (
          <button
            key={`${r.kind}-${r.ticker}-${r.detail}`}
            type="button"
            onClick={() => onOpen(r.ticker)}
            className="flex w-full items-center gap-3 rounded-xl bg-[var(--surface2)] px-3 py-2.5 text-left"
            aria-label={`${r.verb} ${r.ticker} ${r.detail}. Open chart and full plan`}
          >
            <VerbChip verb={r.verb} />
            <span className="text-[17px] font-bold">{r.ticker}</span>
            <span className="mono text-[15px] font-bold">
              {r.detail}
              {r.kind === "strength_trim" && r.verb === "TRIM" && <span className="font-normal text-[var(--dim)]"> · not proven</span>}
            </span>
            <span className="ml-auto self-center text-lg text-[var(--dim)]" aria-hidden="true">›</span>
          </button>
        ))}
      </div>
    </section>
  );
}


function gradeChipStyle(grade: string): { color: string; background: string } {
  if (grade === "A" || grade === "A+")
    return { color: UP, background: "color-mix(in srgb, var(--up) 14%, transparent)" };
  if (grade === "B")
    return { color: AMBER, background: "color-mix(in srgb, var(--accent) 14%, transparent)" };
  return { color: "var(--dim)", background: "var(--surface2)" };
}

// Grades — Desk only (Ani, 2026-11-11: "use the desks grades only" —
// no local grades, no comparison, nothing else in this section). The
// Desk grades for every name the daily computation grades (the
// tracker's snapshots, completed server-side from the same daily
// snapshot for names outside the tracker's universe): A / A+ names
// as prominent chips, the rest in one compact muted grid. Every chip
// opens the name's chart, where
// entry framing is our price-based strategy — the Desk grade never
// drives an action on this board.
function DeskGradesSection({ desk, onOpen }: { desk: Desk; onOpen: (t: string) => void }) {
  const entries = Object.entries(desk.grades).map(([ticker, grade]) => ({ ticker, grade, tenure: deskTenure(desk, ticker) }));
  const rank = (g: string) => (g === "A+" ? 0 : g === "A" ? 1 : 2);
  const aNames = entries
    .filter((n) => n.grade === "A" || n.grade === "A+")
    .sort((a, b) => rank(a.grade) - rank(b.grade) || a.ticker.localeCompare(b.ticker));
  const rest = entries
    .filter((n) => n.grade !== "A" && n.grade !== "A+")
    .sort((a, b) => a.ticker.localeCompare(b.ticker));
  return (
    <section data-board-section="grades" className="order-6 rounded-2xl bg-[var(--surface)] p-4" aria-label="Grades">
      <div className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">
        Grades · {monDay(desk.deskAsOf)}
      </div>
      {aNames.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {aNames.map((n) => (
            <button
              key={n.ticker}
              type="button"
              onClick={() => onOpen(n.ticker)}
              className="mono flex min-h-11 items-center gap-2 rounded-full px-4 py-2 text-base font-bold"
              style={gradeChipStyle(n.grade)}
              aria-label={`${n.ticker}, grade ${n.grade}${n.tenure ? `, held ${n.tenure}` : ""} — open chart`}
            >
              {n.ticker}
              <span className="text-sm">{n.grade}</span>
              {n.tenure && <span className="-ml-1 text-xs font-semibold opacity-80">· {n.tenure}</span>}
            </button>
          ))}
        </div>
      ) : (
        <p className="mt-2 text-sm text-[var(--dim)]">No A names</p>
      )}
      {rest.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {rest.map((n) => (
            <button
              key={n.ticker}
              type="button"
              onClick={() => onOpen(n.ticker)}
              className="mono min-h-11 rounded-full bg-[var(--surface2)] px-3 py-1.5 text-[13px] font-semibold text-[var(--dim)]"
              aria-label={`${n.ticker}, grade ${n.grade}${n.tenure ? `, held ${n.tenure}` : ""} — open chart`}
            >
              {n.ticker} <span className="font-bold text-[var(--text)]">{n.grade}</span>
              {n.tenure && <> · {n.tenure}</>}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

const TIER_LABELS: Record<number, string> = {
  1: "Your holdings & market",
  2: "AI data centers",
  3: "Big tech · AI · chips · memory",
  4: "Market-wide",
  5: "Safer / defensive",
  6: "Quality / long-term ETFs",
};

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------
// Branch + backtest gate (Ani, 2026-12-29): Claude proposes changes,
// Buddy applies them on a claude/<topic> branch, and nothing merges
// to live until it beats its dumb baseline properly — after costs, on
// frozen data, repeated on unseen data — and Ani approves. The panel
// is the control plane; the server enforces the same order, so a
// failed backtest cannot be approved from here or anywhere else.
type GateProposal = import("./api").ChangeProposalRow;

const GATE_STATUS_STYLE: Record<GateProposal["verdict"]["status"], { label: string; bg: string; fg: string }> = {
  registered: { label: "ON BRANCH", bg: "#f2c94c", fg: "#1a1400" },
  failed: { label: "FAILED — NO MERGE", bg: "#c92a2a", fg: "#fff" },
  passed: { label: "PASSED — NEEDS YOUR OK", bg: "#2fbf71", fg: "#04150a" },
  approved: { label: "APPROVED — CLEAR TO MERGE", bg: "#2fbf71", fg: "#04150a" },
  merged: { label: "LIVE", bg: "var(--surface2)", fg: "var(--text)" },
};

function gateInputCls() {
  return "min-h-11 w-full rounded-lg bg-[var(--surface2)] px-3 py-2 text-base text-[var(--text)]";
}

function GateField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-[13px] font-semibold text-[var(--dim)]">{label}</span>
      {children}
    </label>
  );
}

function RegisterChangeForm({ onDone }: { onDone: () => void }) {
  const api = useDashboardApi();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    title: "",
    branch: "claude/",
    author: "Claude" as "Claude" | "Buddy",
    kind: "signal" as "repair" | "signal" | "doctrine",
    activatesSignal: false,
    hypothesis: "",
    baseline: "",
    metric: "",
    requiredEdgePp: "",
    sample: "",
    minSample: "",
    killCriteria: "",
  });
  const set = (k: keyof typeof form, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }));
  const mut = useMutation({
    mutationFn: () =>
      api.registerChangeProposal({
        title: form.title,
        branch: form.branch.trim(),
        author: form.author,
        kind: form.kind,
        activatesSignal: form.activatesSignal,
        hypothesis: form.hypothesis,
        baseline: form.baseline,
        metric: form.metric,
        requiredEdgePp: Number(form.requiredEdgePp),
        sample: form.sample,
        minSample: Number(form.minSample),
        killCriteria: form.killCriteria,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["change-gate"] });
      onDone();
    },
    onError: (e) => setError(e instanceof Error ? e.message : "Could not register."),
  });
  const submit = () => {
    if (!form.title.trim() || !form.hypothesis.trim() || !form.baseline.trim() || !form.metric.trim() || !form.sample.trim() || !form.killCriteria.trim()) {
      setError("Fill every field — the bar, baseline and kill criteria lock before the backtest runs.");
      return;
    }
    if (!/^(claude|buddy)\/[a-z0-9][a-z0-9-]*$/.test(form.branch.trim())) {
      setError("Branch must look like claude/<topic> (lowercase, hyphens).");
      return;
    }
    const edge = Number(form.requiredEdgePp);
    const minSample = Number(form.minSample);
    if (!Number.isFinite(edge) || edge < 0 || !Number.isInteger(minSample) || minSample < 1) {
      setError("Required edge must be a number (pp) and minimum sample a whole number of 1 or more.");
      return;
    }
    if ((form.kind !== "repair" || form.activatesSignal) && edge <= 0) {
      setError("A signal change must beat the baseline by more than 0pp. Set the bar now, before the run.");
      return;
    }
    setError(null);
    mut.mutate();
  };
  return (
    <div className="mt-3 space-y-3">
      <GateField label="What is changing">
        <input aria-label="Change title" className={gateInputCls()} value={form.title} onChange={(e) => set("title", e.target.value)} placeholder="e.g. Trim on confirmed close below support" />
      </GateField>
      <div className="grid grid-cols-2 gap-3">
        <GateField label="Branch (never live directly)">
          <input aria-label="Branch name" className={gateInputCls()} value={form.branch} onChange={(e) => set("branch", e.target.value)} />
        </GateField>
        <GateField label="Proposed by">
          <select aria-label="Proposed by" className={gateInputCls()} value={form.author} onChange={(e) => set("author", e.target.value)}>
            <option value="Claude">Claude</option>
            <option value="Buddy">Buddy</option>
          </select>
        </GateField>
        <GateField label="Kind">
          <select aria-label="Change kind" className={gateInputCls()} value={form.kind} onChange={(e) => set("kind", e.target.value)}>
            <option value="signal">New signal / rule</option>
            <option value="repair">Bug fix (repair)</option>
            <option value="doctrine">Doctrine change</option>
          </select>
        </GateField>
        <GateField label="Must beat baseline by (pp)">
          <input aria-label="Required edge in percentage points" className={gateInputCls()} type="number" step="any" min="0" value={form.requiredEdgePp} onChange={(e) => set("requiredEdgePp", e.target.value)} placeholder="e.g. 1.0" />
        </GateField>
      </div>
      {form.kind === "repair" && (
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" checked={form.activatesSignal} onChange={(e) => set("activatesSignal", e.target.checked)} />
          This fix makes a dormant signal fire for the first time (then it needs a backtest like a new signal)
        </label>
      )}
      <GateField label="Hypothesis — what should happen and why">
        <textarea aria-label="Hypothesis" className={gateInputCls()} rows={2} value={form.hypothesis} onChange={(e) => set("hypothesis", e.target.value)} />
      </GateField>
      <GateField label="Dumb baseline it must beat">
        <input aria-label="Dumb baseline" className={gateInputCls()} value={form.baseline} onChange={(e) => set("baseline", e.target.value)} placeholder="e.g. Hold — do nothing" />
      </GateField>
      <div className="grid grid-cols-2 gap-3">
        <GateField label="Metric">
          <input aria-label="Metric" className={gateInputCls()} value={form.metric} onChange={(e) => set("metric", e.target.value)} placeholder="e.g. 20-session return after costs" />
        </GateField>
        <GateField label="Minimum sample size">
          <input aria-label="Minimum sample size" className={gateInputCls()} type="number" step="1" min="1" value={form.minSample} onChange={(e) => set("minSample", e.target.value)} placeholder="e.g. 200" />
        </GateField>
      </div>
      <GateField label="Sample — which names / dates, frozen how">
        <input aria-label="Sample" className={gateInputCls()} value={form.sample} onChange={(e) => set("sample", e.target.value)} />
      </GateField>
      <GateField label="Kill criteria — what result kills it">
        <textarea aria-label="Kill criteria" className={gateInputCls()} rows={2} value={form.killCriteria} onChange={(e) => set("killCriteria", e.target.value)} />
      </GateField>
      {error && <p className="text-sm font-semibold" style={{ color: DOWN }}>{error}</p>}
      <button type="button" onClick={submit} disabled={mut.isPending} className="min-h-11 rounded-full px-5 text-sm font-bold text-black disabled:opacity-60" style={{ background: AMBER }} aria-label="Register branch change">
        {mut.isPending ? "Registering…" : "Register — lock the bar"}
      </button>
    </div>
  );
}

function RecordResultForm({ proposal, onDone }: { proposal: GateProposal; onDone: () => void }) {
  const api = useDashboardApi();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [f, setF] = useState({
    candidatePct: "", baselinePct: "", unseenCandidatePct: "", unseenBaselinePct: "",
    sampleSize: "", tStat: "", note: "",
    costsIncluded: false, frozenData: false, testsPass: false, parityPass: false, secretScanPass: false,
  });
  const set = (k: keyof typeof f, v: string | boolean) => setF((s) => ({ ...s, [k]: v }));
  const num = (v: string) => (v.trim() === "" ? null : Number(v));
  const mut = useMutation({
    mutationFn: () =>
      api.recordBacktestResult({
        id: proposal.id,
        candidatePct: Number(f.candidatePct),
        baselinePct: Number(f.baselinePct),
        unseenCandidatePct: num(f.unseenCandidatePct),
        unseenBaselinePct: num(f.unseenBaselinePct),
        costsIncluded: f.costsIncluded,
        frozenData: f.frozenData,
        sampleSize: Number(f.sampleSize),
        tStat: num(f.tStat),
        testsPass: f.testsPass,
        parityPass: f.parityPass,
        secretScanPass: f.secretScanPass,
        note: f.note,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["change-gate"] });
      onDone();
    },
    onError: (e) => setError(e instanceof Error ? e.message : "Could not record the result."),
  });
  const submit = () => {
    if (num(f.candidatePct) == null || num(f.baselinePct) == null || num(f.sampleSize) == null) {
      setError("Candidate %, baseline % and sample size are required — one result, recorded once.");
      return;
    }
    setError(null);
    mut.mutate();
  };
  const check = (k: "costsIncluded" | "frozenData" | "testsPass" | "parityPass" | "secretScanPass", label: string) => (
    <label className="flex min-h-11 items-center gap-2 text-sm">
      <input type="checkbox" checked={f[k]} onChange={(e) => set(k, e.target.checked)} aria-label={label} />
      {label}
    </label>
  );
  return (
    <div className="mt-3 space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <GateField label="Branch result %">
          <input aria-label="Candidate result percent" className={gateInputCls()} type="number" step="any" value={f.candidatePct} onChange={(e) => set("candidatePct", e.target.value)} />
        </GateField>
        <GateField label="Dumb baseline %">
          <input aria-label="Baseline result percent" className={gateInputCls()} type="number" step="any" value={f.baselinePct} onChange={(e) => set("baselinePct", e.target.value)} />
        </GateField>
        <GateField label="Unseen data: branch %">
          <input aria-label="Unseen candidate percent" className={gateInputCls()} type="number" step="any" value={f.unseenCandidatePct} onChange={(e) => set("unseenCandidatePct", e.target.value)} placeholder="blank = not run (fails gate)" />
        </GateField>
        <GateField label="Unseen data: baseline %">
          <input aria-label="Unseen baseline percent" className={gateInputCls()} type="number" step="any" value={f.unseenBaselinePct} onChange={(e) => set("unseenBaselinePct", e.target.value)} />
        </GateField>
        <GateField label="Sample size (n)">
          <input aria-label="Sample size" className={gateInputCls()} type="number" step="1" min="0" value={f.sampleSize} onChange={(e) => set("sampleSize", e.target.value)} />
        </GateField>
        <GateField label="t value of the edge (dates, not rows)">
          <input aria-label="t value of the edge" className={gateInputCls()} type="number" step="any" value={f.tStat} onChange={(e) => set("tStat", e.target.value)} placeholder="blank = not measured (fails gate)" />
        </GateField>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2">
        {check("costsIncluded", "Costs included")}
        {check("frozenData", "Frozen point-in-time data")}
        {check("testsPass", "Tests pass")}
        {check("parityPass", "Dashboard and desk match")}
        {check("secretScanPass", "Secret scan passes")}
      </div>
      <GateField label="Note — where the full report lives">
        <input aria-label="Result note" className={gateInputCls()} value={f.note} onChange={(e) => set("note", e.target.value)} />
      </GateField>
      {error && <p className="text-sm font-semibold" style={{ color: DOWN }}>{error}</p>}
      <button type="button" onClick={submit} disabled={mut.isPending} className="min-h-11 rounded-full px-5 text-sm font-bold text-black disabled:opacity-60" style={{ background: AMBER }} aria-label={`Record backtest result for ${proposal.title}`}>
        {mut.isPending ? "Recording…" : "Record result — once, no re-runs"}
      </button>
    </div>
  );
}

function GateProposalCard({ proposal }: { proposal: GateProposal }) {
  const api = useDashboardApi();
  const queryClient = useQueryClient();
  const [showResult, setShowResult] = useState(false);
  const [commit, setCommit] = useState("");
  const [error, setError] = useState<string | null>(null);
  const v = proposal.verdict;
  const style = GATE_STATUS_STYLE[v.status];
  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ["change-gate"] });
  const approveMut = useMutation({
    mutationFn: () => api.approveChangeProposal({ id: proposal.id }),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof Error ? e.message : "Could not approve."),
  });
  const mergeMut = useMutation({
    mutationFn: () => api.markChangeMerged({ id: proposal.id, mergeCommit: commit.trim() }),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof Error ? e.message : "Could not record the merge."),
  });
  return (
    <article className="rounded-xl bg-[var(--surface2)] p-3" aria-label={`Branch change ${proposal.title}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full px-2.5 py-1 text-[11px] font-bold" style={{ background: style.bg, color: style.fg }}>{style.label}</span>
        <span className="mono text-[13px] text-[var(--dim)]">{proposal.branch}</span>
        <span className="text-[13px] text-[var(--dim)]">
          {proposal.author} · {v.effectiveKind === "repair" ? "bug fix" : v.effectiveKind}
          {proposal.kind === "repair" && proposal.activatesSignal ? " (activates a signal)" : ""}
        </span>
      </div>
      <h3 className="mt-1.5 text-base font-bold leading-snug">{proposal.title}</h3>
      <p className="mt-0.5 text-sm font-semibold">{v.headline}</p>
      <dl className="mt-2 space-y-1 text-sm leading-snug">
        <div><dt className="inline font-semibold text-[var(--dim)]">Hypothesis: </dt><dd className="inline">{proposal.hypothesis}</dd></div>
        <div><dt className="inline font-semibold text-[var(--dim)]">Must beat: </dt><dd className="inline">{proposal.baseline} by {proposal.requiredEdgePp}pp on {proposal.metric}</dd></div>
        <div><dt className="inline font-semibold text-[var(--dim)]">Sample: </dt><dd className="inline">{proposal.sample} (n ≥ {proposal.minSample})</dd></div>
        <div><dt className="inline font-semibold text-[var(--dim)]">Kills it: </dt><dd className="inline">{proposal.killCriteria}</dd></div>
        {proposal.result?.note && (
          <div><dt className="inline font-semibold text-[var(--dim)]">Result note: </dt><dd className="inline">{proposal.result.note}</dd></div>
        )}
      </dl>
      <ul className="mt-2 space-y-1 text-sm">
        {v.checks.map((c) => (
          <li key={c.label} className="flex gap-2">
            <span aria-hidden="true" style={{ color: c.ok === true ? UP : c.ok === false ? DOWN : "var(--dim)" }}>
              {c.ok === true ? "✓" : c.ok === false ? "✗" : "·"}
            </span>
            <span>
              {c.label} <span className="text-[var(--dim)]">— {c.detail}</span>
            </span>
          </li>
        ))}
      </ul>
      {error && <p className="mt-2 text-sm font-semibold" style={{ color: DOWN }}>{error}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {v.status === "registered" && (
          <button type="button" onClick={() => setShowResult((s) => !s)} className="min-h-11 rounded-full bg-[var(--surface)] px-4 text-sm font-bold" aria-label={`Record backtest for ${proposal.title}`} aria-expanded={showResult}>
            {showResult ? "Hide result form" : "Record backtest result"}
          </button>
        )}
        {v.canApprove && (
          <button type="button" onClick={() => approveMut.mutate()} disabled={approveMut.isPending} className="min-h-11 rounded-full px-4 text-sm font-bold disabled:opacity-60" style={{ background: UP, color: "#04150a" }} aria-label={`Approve ${proposal.title} to go live`}>
            {approveMut.isPending ? "Approving…" : "Approve to go live"}
          </button>
        )}
        {v.canMerge && (
          <>
            <input aria-label="Merge commit hash" className="min-h-11 w-44 rounded-full bg-[var(--surface)] px-4 text-sm" placeholder="merge commit" value={commit} onChange={(e) => setCommit(e.target.value)} />
            <button
              type="button"
              disabled={mergeMut.isPending}
              onClick={() => {
                if (!/^[0-9a-f]{7,40}$/i.test(commit.trim())) {
                  setError("Paste the merge commit hash (7+ hex characters) after merging the branch to live.");
                  return;
                }
                setError(null);
                mergeMut.mutate();
              }}
              className="min-h-11 rounded-full px-4 text-sm font-bold text-black disabled:opacity-60"
              style={{ background: AMBER }}
              aria-label={`Mark ${proposal.title} merged to live`}
            >
              {mergeMut.isPending ? "Recording…" : "Mark merged to live"}
            </button>
          </>
        )}
      </div>
      {showResult && v.status === "registered" && (
        <RecordResultForm proposal={proposal} onDone={() => setShowResult(false)} />
      )}
    </article>
  );
}

function ChangeGatePanel() {
  const api = useDashboardApi();
  const [showRegister, setShowRegister] = useState(false);
  const gateQ = useQuery({
    queryKey: ["change-gate"],
    queryFn: () => api.getChangeGate({}),
    refetchInterval: 60_000,
  });
  const proposals = gateQ.data?.proposals ?? [];
  const open = proposals.filter((p) => p.verdict.status !== "merged" && p.verdict.status !== "failed");
  const closed = proposals.filter((p) => p.verdict.status === "merged" || p.verdict.status === "failed");
  return (
    <section data-board-section="change-gate" className="order-6 rounded-2xl bg-[var(--surface)] p-4" aria-label="Branch changes and backtest gate">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Branch changes — backtest before live</h2>
        <button type="button" onClick={() => setShowRegister((s) => !s)} className="min-h-11 rounded-full bg-[var(--surface2)] px-4 text-sm font-bold" aria-label="Register a branch change" aria-expanded={showRegister}>
          {showRegister ? "Hide form" : "Register branch change"}
        </button>
      </div>
      <p className="mt-1.5 text-sm leading-snug text-[var(--dim)]">
        Claude proposes, Buddy builds it on a <span className="mono">claude/…</span> branch. Nothing merges to live until it
        beats its dumb baseline by the pre-registered bar — after costs, on frozen data, repeated on unseen data — with
        tests, dashboard/desk parity and the secret scan green, and your approval. A failed backtest stays failed:
        retesting means a new registration, the bar never moves after the numbers are seen.
      </p>
      {showRegister && <RegisterChangeForm onDone={() => setShowRegister(false)} />}
      {gateQ.isPending && <p className="mt-3 text-sm text-[var(--dim)]">Loading…</p>}
      {gateQ.isError && <p className="mt-3 text-sm font-semibold" style={{ color: DOWN }}>Could not load branch changes.</p>}
      {gateQ.data && proposals.length === 0 && (
        <p className="mt-3 text-sm text-[var(--dim)]">No branch changes registered yet. The first Claude proposal gets registered here before its backtest runs.</p>
      )}
      <div className="mt-3 space-y-3">
        {[...open, ...closed].map((p) => (
          <GateProposalCard key={p.id} proposal={p} />
        ))}
      </div>
    </section>
  );
}

function DashboardBoard() {
  const api = useDashboardApi();
  const { capabilities } = useDashboardRuntime();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [deepLink] = useState(parseDeepLink);
  const deepLinkApplied = useRef(false);
  const openTicker = (t: string) => {
    setSelected(t);
  };
  const closeTicker = () => {
    setSelected(null);
  };
  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState(0);
  const [sort, setSort] = useState<"score" | "day" | "dist9" | "az">("score");
  const lastAutoRefreshAt = useRef(0);

  // The board re-reads itself on a timer (2026-12-07 live fix): a
  // direct getDashboard poll every 30s while any session is live
  // (120s when fully closed), independent of the price-refresh
  // mutation below — so stored snapshots written by the refresh
  // writers / cron land on screen even if one price poll is slow
  // or fails, and the board never sits still while it is open.
  const dashQ = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.getDashboard({}),
    refetchInterval: () => (marketState() === "Closed" ? 120_000 : 30_000),
  });
  const refreshMut = useMutation({
    mutationFn: () => api.refreshDashboard({}),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["detail"] });
      void queryClient.invalidateQueries({ queryKey: ["intraday"] });
    },
  });

  // Live prices: while the market is open OR in any extended
  // session (pre-market 4:00–9:30 / after-hours 16:00–20:00 /
  // overnight 20:00–04:00 ET, when quotes still move) the open
  // dashboard polls the prices-only refreshPrices action every 60
  // seconds and re-renders prices + day changes in place — no
  // reload, no manual Refresh — and fires IMMEDIATELY when the tab
  // becomes visible again, so returning to the board fetches fresh
  // prices on the spot instead of waiting out the interval
  // (2026-12-07 live fix; the cadence was 90s and a backgrounded
  // tab's return only re-read stored data). When the market is
  // fully closed the same poll still fires every 15 minutes: the
  // quotes it returns are the last close (nothing can move), but
  // the re-check is real, so the board's price-freshness time keeps
  // advancing instead of sitting on the evening's last refresh all
  // night (Ani, 2026-11-12: nothing still at any time). Grades, the
  // paper trade, the guard, risk and holdings are NOT part of this
  // poll; the separate sources poll below keeps those panels
  // current. The board/detail/intraday queries ALSO self-poll their
  // reads (see dashQ / detailQ / IntradayChart), so the display
  // converges even between price polls.
  const [liveAt, setLiveAt] = useState<string | null>(null);
  // Tickers the last poll could not fetch — surfaced as "not updating"
  // next to the Live readout instead of a blanket freshness claim.
  const [liveFailed, setLiveFailed] = useState<string[]>([]);
  const liveMut = useMutation({
    mutationFn: () => api.refreshPrices({}),
    onSuccess: (res) => {
      setLiveAt(res.refreshedAt);
      setLiveFailed(res.failed);
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["detail"] });
      // The intraday chart's live line rides the detail snapshot, but
      // its bars are a separate query — invalidate them too, so a
      // price poll moves the 15m view in the same tick (previously
      // only the full Refresh did).
      void queryClient.invalidateQueries({ queryKey: ["intraday"] });
    },
  });
  const liveBusyRef = useRef(false);
  const liveMutateRef = useRef(liveMut.mutate);
  liveMutateRef.current = liveMut.mutate;
  const lastClosedPollAt = useRef(0);
  useEffect(() => {
    const tick = (force = false) => {
      // Fully closed: re-check on a 15-minute cadence (see above) —
      // a visibility return does not force past it, since closed
      // quotes cannot move; open / extended hours: every tick
      // (60 seconds), and a visibility return forces a tick.
      if (marketState() === "Closed") {
        if (Date.now() - lastClosedPollAt.current < 15 * 60 * 1000) return;
        lastClosedPollAt.current = Date.now();
      } else if (force) {
        lastClosedPollAt.current = 0;
      }
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      if (liveBusyRef.current) return;
      liveBusyRef.current = true;
      liveMutateRef.current(undefined, {
        onSettled: () => {
          liveBusyRef.current = false;
        },
      });
    };
    tick();
    const id = window.setInterval(() => tick(), 60_000);
    const onVisible = () => {
      if (document.visibilityState === "visible") tick(true);
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  // Live sources: the file-backed panels (Desk grades, the paper
  // tracks, the grades snapshot behind the earnings guard, chart markers) must
  // never sit still either (Ani, 2026-11-12). Grades land once, at
  // the EOD completed run (~16:11 ET) — so the open dashboard polls
  // refreshSources every 20 seconds only through that weekday
  // window (15:55–16:35 ET), when a grade change must appear without
  // lag, and every 3 minutes otherwise (the evening sources still
  // move: Desk tracker capture ~19:39, desk nightly record ~19:51,
  // C5-V3 update 20:05). The grades-dashboard-listener hook wakes
  // the worker on grades.json change to refresh server-side at once;
  // this poll is the open board catching that landing. Returning to
  // the tab re-checks on the spot. On success the board + any open
  // detail view re-render in place.
  const sourcesMut = useMutation({
    mutationFn: () => api.refreshSources({}),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["detail"] });
    },
  });
  const sourcesBusyRef = useRef(false);
  const sourcesMutateRef = useRef(sourcesMut.mutate);
  sourcesMutateRef.current = sourcesMut.mutate;
  useEffect(() => {
    let id: number | undefined;
    const schedule = () => {
      const { tradingDay, minutes } = etNowParts();
      const gradeWindow = tradingDay && minutes >= 955 && minutes < 995; // 15:55–16:35 ET
      id = window.setTimeout(tick, gradeWindow ? 20_000 : 180_000);
    };
    const tick = () => {
      schedule();
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      if (sourcesBusyRef.current) return;
      sourcesBusyRef.current = true;
      sourcesMutateRef.current(undefined, {
        onSettled: () => {
          sourcesBusyRef.current = false;
        },
      });
    };
    tick();
    const onVisible = () => {
      if (document.visibilityState === "visible") {
        if (id !== undefined) window.clearTimeout(id);
        tick();
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      if (id !== undefined) window.clearTimeout(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  const dash = dashQ.data;

  // Deep link, applied once: when the board data is in and the linked
  // ticker is on it, open its detail — on Daily, like every chart open
  // (a tf param on the link is not applied; see parseDeepLink). A link
  // whose ticker is not on the board (or which carried no ticker —
  // parseDeepLink already returned null) leaves the board untouched.
  useEffect(() => {
    if (!deepLink || deepLinkApplied.current || !dash || dash.snapshots.length === 0) return;
    deepLinkApplied.current = true;
    if (dash.snapshots.some((s) => s.ticker === deepLink.ticker)) {
      setSelected(deepLink.ticker);
    }
  }, [dash, deepLink]);

  // Holding preloads share the detail view's cache key so opening a
  // holding is instant. (They used to also feed the NEXT headline
  // into the action rows; the 2026-12-06 wording purge removed that
  // line from the board — the headline lives in the detail view.)
  useQuery({
    queryKey: ["detail", "IREN"],
    queryFn: () => api.getTickerDetail({ ticker: "IREN" }),
    enabled: !!dash && dash.snapshots.some((s) => s.ticker === "IREN"),
  });
  useQuery({
    queryKey: ["detail", "QQQ"],
    queryFn: () => api.getTickerDetail({ ticker: "QQQ" }),
    enabled: !!dash && dash.snapshots.some((s) => s.ticker === "QQQ"),
  });

  // Cached data shows instantly; if it is missing or more than
  // 10 minutes old, run the full refresh — and re-check that every
  // time fresh dashboard data lands or the tab becomes visible again
  // (throttled to one auto-refresh per 10 minutes), so the board never
  // sits on an old full snapshot while it is being looked at.
  useEffect(() => {
    if (!dash || refreshMut.isPending) return;
    const stale = !dash.refreshedAt || Date.now() - new Date(dash.refreshedAt).getTime() > 10 * 60 * 1000;
    if ((dash.snapshots.length === 0 || stale) && Date.now() - lastAutoRefreshAt.current > 10 * 60 * 1000) {
      lastAutoRefreshAt.current = Date.now();
      refreshMut.mutate();
    }
  }, [dash, refreshMut]);

  // Returning to the tab re-reads the board immediately; the
  // staleness check above and the sources poll then converge anything
  // that changed while it was in the background.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [queryClient]);

  const byTicker = useMemo(() => new Map((dash?.snapshots ?? []).map((s) => [s.ticker, s])), [dash]);
  const filtered = useMemo(() => {
    let list = dash?.snapshots ?? [];
    if (tierFilter > 0) list = list.filter((s) => s.tier === tierFilter);
    const q = search.trim().toUpperCase();
    if (q) list = list.filter((s) => s.ticker.includes(q) || s.name.toUpperCase().includes(q));
    const sorted = [...list];
    if (sort === "score") sorted.sort((a, b) => b.score - a.score);
    if (sort === "day") sorted.sort((a, b) => (b.changePercent ?? -999) - (a.changePercent ?? -999));
    if (sort === "dist9") sorted.sort((a, b) => Math.abs(a.dist9 ?? 999) - Math.abs(b.dist9 ?? 999));
    if (sort === "az") sorted.sort((a, b) => a.ticker.localeCompare(b.ticker));
    return sorted;
  }, [dash, tierFilter, search, sort]);

  if (selected) {
    return (
      <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
        <DetailView key={selected} ticker={selected} onBack={closeTicker} liveAt={liveAt} liveStale={liveFailed.includes(selected)} />
      </div>
    );
  }

  const qqq = byTicker.get("QQQ");
  const vixy = byTicker.get("VIXY");
  // The header quotes the same ONE live price as every card and
  // watchlist row (livePriceOf) — never the stored regular close
  // (2026-12-08 audit: the header printed QQQ +0.9% off the close
  // while the board below it showed the live −0.3%).
  const qqqLp = qqq ? livePriceOf(qqq) : null;
  const vixyLp = vixy ? livePriceOf(vixy) : null;
  // Guard rows stay while the armed window is open, event day
  // included (buildMajorEvents already drops them after it).
  const guardDates = (dash?.majorEvents ?? []).filter((m) => m.guardEvent);
  const state = marketState();

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      {/* Sticky summary strip */}
      <header className="sticky top-0 z-20 border-b border-[var(--border)] bg-[var(--bg)]/95 pt-safe backdrop-blur">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 px-4 py-2.5">
          {/* Market pill without session wording (2026-12-06
              one-price rule): Open in the regular session, Live
              whenever any session is trading, Closed otherwise —
              never "Pre-market" / "After hours" / "Overnight". */}
          <span
            className="whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold"
            style={{ background: state === "Open" ? UP : "var(--surface2)", color: state === "Open" ? "#04150a" : "var(--text)" }}
          >
            {state === "Open" ? "Open" : state === "Closed" ? "Closed" : "Live"}
          </span>
          <span className={`mono whitespace-nowrap text-sm font-semibold${qqqLp?.aged ? " opacity-55" : ""}`}>
            QQQ <span style={{ color: dirColor(qqqLp?.pctVsPrev) }}>{qqqLp ? pct(qqqLp.pctVsPrev) : "—"}</span>{" "}
            <span className="text-[11px] font-normal text-[var(--dim)]">market benchmark</span>
          </span>
          <span className={`mono whitespace-nowrap text-sm font-semibold${vixyLp?.aged ? " opacity-55" : ""}`}>
            VIXY <span style={{ color: dirColor(vixyLp?.pctVsPrev) }}>{vixyLp ? pct(vixyLp.pctVsPrev) : "—"}</span>{" "}
            <span className="text-[11px] font-normal text-[var(--dim)]">fear index fund</span>
          </span>
          <button
            type="button"
            onClick={() => refreshMut.mutate()}
            disabled={refreshMut.isPending}
            className="min-h-11 rounded-full px-4 text-sm font-bold text-black disabled:opacity-60"
            style={{ background: AMBER }}
            aria-label="Refresh prices now"
          >
            {refreshMut.isPending ? "Updating…" : "Refresh"}
          </button>
        </div>
        {/* Freshness tags only (2026-12-06 wording purge): the mood
            sentence that used to lead this line is gone — the mood
            word itself rides in the header row above; what remains
            here is data (live clock / updated time / stale tickers). */}
        <div className="px-4 pb-2 text-[13px] leading-snug text-[var(--dim)]">
          {dash ? (
            <span className="mono">
              {state !== "Closed" && liveAt != null ? (
                <>
                  <span style={{ color: UP }}>● Live</span> · {clockET(liveAt)}
                  {liveFailed.length > 0 && (
                    <span style={{ color: AMBER }}>
                      {" "}
                      · {liveFailed.length} stale: {liveFailed.slice(0, 4).join(", ")}
                      {liveFailed.length > 4 ? ` +${liveFailed.length - 4}` : ""}
                    </span>
                  )}
                  {liveMut.isPending ? " · updating…" : ""}
                </>
              ) : (
                <>
                  Updated {timeET(dash.refreshedAt)} ET
                  {refreshMut.isPending ? " · updating…" : ""}
                </>
              )}
            </span>
          ) : (
            "Loading…"
          )}
        </div>
        {/* No guard line in the header (2026-11-25 dedup — it
            previously appeared four times). */}
      </header>

      <main className="flex flex-col gap-3 px-4 py-3 pb-10">
        {dashQ.isPending && !dash && (
          <div className="rounded-2xl bg-[var(--surface)] p-6 text-center text-[var(--dim)]">Loading…</div>
        )}
        {dash && dash.snapshots.length === 0 && (
          <div className="rounded-2xl bg-[var(--surface)] p-6 text-center">
            <p className="font-semibold">No prices yet</p>
            <p className="mt-1 text-sm text-[var(--dim)]">{refreshMut.isPending ? "Fetching…" : "Tap Refresh"}</p>
          </div>
        )}

        {/* Trader order (Ani, 2026-12-13): (1) POSITIONS first —
            most important, status pill in its header; (2) BEST BUYS
            (rotation candidates, ranked, top 5) — no deep scroll;
            (3) Today grade-change chips + action queue, only when
            they exist; (4) #72 rotation donut (basket/regime only,
            never holdings/candidates); (5) catalysts; (6) #72 panel;
            (7) reference last — Desk grades, watchlist. Removed from
            the main UI (data/jobs keep running): paper tracker chart,
            rotation-vs-QQQ graph. */}
        {dash && <PositionsPanel dash={dash} byTicker={byTicker} onOpen={openTicker} />}
        {dash && <ConvertCard dash={dash} onOpen={openTicker} />}
        {dash && <BestBuysPanel dash={dash} byTicker={byTicker} onOpen={openTicker} />}
        {dash && <TodayPanel today={dash.today} asOf={dash.desk?.deskAsOf ?? null} />}
        {dash && <ActionQueue dash={dash} onOpen={openTicker} />}
        {/* Rotation donut paired with Catalysts (2026-12-13: donut
            card alone left the right 5/6 of its row blank on
            desktop). Mobile stacks in the same DOM order. */}
        <div data-board-section="rotation-catalysts" className="order-5 flex flex-col gap-3 lg:flex-row lg:items-stretch">
          {dash && <RotationPanel dash={dash} onOpen={openTicker} />}

        {/* Catalysts — the verified timeline only (2026-12-09
            audit): company-verified earnings (earnings_verified.json)
            + macro-calendar prints (Fed/BLS), future dates only,
            soonest-first by date then release time. The old section
            mixed in Yahoo-sourced earnings dates and past events —
            every unverified or past entry is dropped server-side.
            News headlines (search-sourced) stay below the dates. */}
        {dash && (
          <section data-board-section="catalysts" className="min-w-0 flex-1 rounded-2xl bg-[var(--surface)] p-4" aria-label="Upcoming events">
            <h2 className="text-sm font-bold uppercase tracking-wide text-[var(--dim)]">Upcoming events</h2>
            <div className="mt-2 grid gap-1.5 lg:grid-cols-2">
              {/* The event that holds back buys leads the list (the chip law
                  was missing here while its window was open). */}
              {guardDates.map((m) => (
                <div key={m.label} className="flex gap-2 rounded-lg bg-[var(--surface2)] px-2.5 py-1.5">
                  <div className="mono w-20 shrink-0 text-sm font-bold text-[var(--dim)]">{dateLabel(m.eventDate)}</div>
                  <div className="text-sm leading-snug">
                    <span className="mono font-bold">{m.label.split(" — ")[0]}</span>
                    <span className="text-[var(--dim)]"> · wait to buy until this passes</span>
                  </div>
                </div>
              ))}
              {dash.catalystTimeline.slice(0, 6).map((c, i) => (
                <div
                  key={`${c.date}-${c.label}-${i}`}
                  className="flex gap-2 rounded-lg px-2.5 py-1.5"
                  style={{ background: c.kind === "earnings" ? "color-mix(in srgb, var(--accent) 13%, transparent)" : "var(--surface2)" }}
                >
                  <div className="mono w-20 shrink-0 text-sm font-bold" style={{ color: c.kind === "earnings" ? AMBER : "var(--dim)" }}>
                    {dateLabel(c.date)}
                  </div>
                  <div className="text-sm leading-snug">
                    <span className="mono font-bold">{c.label}</span>
                    {c.time && <span className="text-[var(--dim)]"> · {c.time === "AMC" ? "after market close" : c.time === "BMO" ? "before market open" : `${c.time} ET`}</span>}
                  </div>
                </div>
              ))}
              {dash.catalystTimeline.length + guardDates.length === 0 && <p className="text-sm text-[var(--dim)]">None confirmed</p>}
            </div>
            {dash.catalysts.length > 0 && (
              <>
                <div className="mt-4 text-sm font-bold uppercase tracking-wide text-[var(--dim)]">News</div>
                <div className="mt-2 space-y-2.5">
                  {dash.catalysts.slice(0, 3).map((c, i) => (
                    <div key={i} className="text-sm leading-snug">
                      <span className="mono text-[11px] font-semibold uppercase" style={{ color: AMBER }}>{c.topic}</span>
                      <br />
                      {c.url ? (
                        <a href={c.url} target="_blank" rel="noreferrer" className="font-medium underline decoration-[var(--border)] underline-offset-2">
                          {c.title}
                        </a>
                      ) : (
                        <span className="font-medium">{c.title}</span>
                      )}
                      {c.source && <span className="text-xs text-[var(--dim)]"> · {c.source}</span>}
                      {c.publishedAt && <span className="text-xs text-[var(--dim)]"> · {dateLabel(c.publishedAt.slice(0, 10))}</span>}
                    </div>
                  ))}
                </div>
              </>
            )}
          </section>
        )}
        </div>

        {/* Live strategy — #72 subsector rotation paper track (system
            of record). Live-strategy-only: no #33 / H3 / C5-V3
            content on the board (2026-11-25). QQQ appears here only
            as the labelled risk-off benchmark leg. */}
        {/* Strategy summary card removed (Ani 2026-12-13: tracker not needed on board; data/jobs keep running, donut conveys rotation). */}

        {/* Branch + backtest gate — artifact control plane only;
            the static desk hides it like the settings editor. */}
        {capabilities.editableSettings && <ChangeGatePanel />}

        {/* Grades — the DeepMatter Desk's grades only (reference) */}
        {dash?.desk && <DeskGradesSection desk={dash.desk} onOpen={openTicker} />}

        {/* Watchlist */}
        {dash && (
          <section data-board-section="watchlist" className="order-7" aria-label="Watchlist">
            <div className="flex items-center gap-2">
              <input
                aria-label="Search tickers"
                className="min-h-11 min-w-0 flex-1 rounded-full bg-[var(--surface)] px-4 text-base"
                placeholder="Search ticker…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <select aria-label="Sort watchlist" className="min-h-11 rounded-full bg-[var(--surface)] px-3 text-sm" value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
                <option value="score">Best overall</option>
                <option value="day">Today's move</option>
                <option value="dist9">Closest to 9-day average</option>
                <option value="az">A–Z</option>
              </select>
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {[0, 2, 3, 4, 5, 6].map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTierFilter(t)}
                  aria-label={t === 0 ? "Show all groups" : `Show only ${TIER_LABELS[t]}`}
                  aria-pressed={tierFilter === t}
                  className="min-h-11 rounded-full px-3.5 text-sm font-semibold"
                  style={{ background: tierFilter === t ? AMBER : "var(--surface)", color: tierFilter === t ? "#000" : "var(--text)" }}
                >
                  {t === 0 ? "All" : TIER_LABELS[t]}
                </button>
              ))}
            </div>
            {/* IREN and QQQ lead the board, so they have no group here, but a
                search for them must still find them (it drew an empty list). */}
            {(search.trim() ? [1, 2, 3, 4, 5, 6] : [2, 3, 4, 5, 6])
              .filter((t) => tierFilter === 0 || tierFilter === t)
              .map((t) => {
                const rows = filtered.filter((s) => s.tier === t);
                if (!rows.length) return null;
                return (
                  <div key={t} className="mt-3">
                    <div className="px-1 text-xs font-bold uppercase tracking-wide text-[var(--dim)]">{TIER_LABELS[t]}</div>
                    <div className="mt-1.5 space-y-1.5">
                      {rows.map((s) => {
                        const strip = dash.decisionStrips[s.ticker] ?? null;
                        const lp = livePriceOf(s);
                        // Every graded name carries its grade on its row
                        // (2026-12-15: watchlist rows showed no grade at
                        // all; only the Desk section and detail did).
                        // SPY / VIXY are ungraded macro context — no letter.
                        const grade = dash.desk?.grades[s.ticker];
                        return (
                          <button
                            key={s.ticker}
                            type="button"
                            onClick={() => openTicker(s.ticker)}
                            className="flex min-h-[52px] w-full items-center gap-3 rounded-xl bg-[var(--surface)] px-3 py-2 text-left"
                            aria-label={`Open ${s.ticker} chart${grade ? `, grade ${grade}` : ""}`}
                          >
                            <span className="mono w-[4.5rem] shrink-0 text-base font-bold">
                              {s.ticker}
                              {grade && (
                                <span className="ml-1.5 text-[13px]" style={{ color: grade === "A" || grade === "A+" ? UP : "var(--dim)" }}>
                                  {grade}
                                </span>
                              )}
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className={`mono block text-sm font-semibold ${lp?.aged ? "opacity-55" : ""}`}>${fmt(lp?.price ?? s.price)}</span>
                              {strip && <DecisionChip strip={strip} />}
                            </span>
                            <span className={`mono w-16 shrink-0 text-right text-sm font-bold ${lp?.aged ? "opacity-55" : ""}`} style={{ color: dirColor(lp?.pctVsPrev ?? s.changePercent) }}>
                              {pct(lp?.pctVsPrev ?? s.changePercent)}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            {filtered.length === 0 && <p className="py-6 text-center text-sm text-[var(--dim)]">No matches</p>}
          </section>
        )}
      </main>
    </div>
  );
}


// The one dashboard UI, shared verbatim by the artifact dashboard and
// the DeepMatter desk. Hosts differ only in the data adapter and
// capabilities they inject here — never in rendering.
export function DashboardApp({
  api,
  capabilities,
}: {
  api: DashboardApi;
  capabilities: DashboardCapabilities;
}) {
  return (
    <DashboardRuntimeProvider value={{ api, capabilities }}>
      <DashboardBoard />
    </DashboardRuntimeProvider>
  );
}
