// Action pill colors (Ani, 2026-12-25: "you can have the action like
// buy in green, wait in yellow and sell in red"). ONE mapping for
// every action pill/badge/label on both surfaces — Best Buys rows,
// position/watchlist decision chips, the detail decision strip, the
// Now queue verb chips, the top status pill, the detail Action line,
// and chart Buy/Sell/Trim markers + legend. Presentation only: no
// eligibility, state, grade, trigger, or ranking reads these colors,
// and the action word always stays on the pill (never color alone).
//
// Solid fills with fixed foregrounds, chosen for readable contrast
// on both the dark and light themes (the fills do not change with
// theme, so the pairing is identical on both):
//   BUY   green  #2fbf71 on near-black text
//   WAIT  yellow #f2c94c on dark-brown text
//   SELL  red    #c92a2a on white text
//   TRIM  orange #f08c00 on dark-brown text (between wait and sell;
//         TAKE PROFIT and an armed transfer "Move" step are trims)
//   HOLD  neutral surface/dim (theme vars) — deliberately NOT green,
//         so Hold never reads as Buy at a glance
//   DECIDE (earnings-eve queue verb) is a wait-family state: yellow.
//   WATCH (VWAP fade, info-only since Dec 29, 2026) is neutral
//   Hold styling — never trim orange, it is not an instruction.
export type ActionKind = "buy" | "wait" | "sell" | "trim" | "hold";

export const ACTION_COLORS: Record<ActionKind, { background: string; color: string }> = {
  buy: { background: "#2fbf71", color: "#04150a" },
  wait: { background: "#f2c94c", color: "#2a1e00" },
  sell: { background: "#c92a2a", color: "#ffffff" },
  trim: { background: "#f08c00", color: "#241300" },
  hold: { background: "var(--surface2)", color: "var(--dim)" },
};

// Chart marker/legend ink (no pill fill behind it): same hues,
// brightened where the pill fill is darkened for text contrast.
export const ACTION_INK: Record<ActionKind, string> = {
  buy: "#2fbf71",
  wait: "#f2c94c",
  sell: "#f0524d",
  trim: "#f08c00",
  hold: "var(--dim)",
};

// Classify an action word/label into its color family. Matching is
// by leading verb so full labels ("TRIM — CLOSE CONFIRMED THE
// BREAK", "Wait — no action", "Move 15% to LRCX") color correctly.
// Unknown words fall back to neutral Hold styling, never a guessed
// buy/sell color.
export function actionKindOf(label: string): ActionKind {
  const w = label.trim().toUpperCase();
  if (w.startsWith("BUY") || w.startsWith("ENTER")) return "buy";
  if (w.startsWith("SELL")) return "sell";
  if (w.startsWith("TRIM") || w.startsWith("TAKE PROFIT") || w.startsWith("MOVE")) return "trim";
  if (w.startsWith("WAIT") || w.startsWith("DECIDE") || w.startsWith("WAITING")) return "wait";
  return "hold";
}

export function actionPillStyle(label: string): { background: string; color: string } {
  return ACTION_COLORS[actionKindOf(label)];
}
