// Watchlist universe (tiers), shared by artifact server and desk.
export const TIERS: { tier: number; label: string; tickers: string[] }[] = [
  { tier: 1, label: "Your holdings & market", tickers: ["IREN", "QQQ"] },
  { tier: 2, label: "AI data centers", tickers: ["CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"] },
  {
    tier: 3,
    label: "Big tech · AI · chips · memory",
    // AMZN / NFLX joined the grading universe 2026-12-04 (56 graded
    // names) but were missing here, so they showed a grade chip with
    // no snapshot, watchlist row or detail view behind it
    // (2026-12-15 fix).
    tickers: ["NVDA", "MSFT", "GOOGL", "META", "AMD", "AVGO", "ORCL", "PLTR", "MU", "WDC", "STX", "SNDK", "DRAM", "SMH", "TSM", "ASML", "LRCX", "AMAT", "KLAC", "SNPS", "CDNS", "ARM", "AAPL", "AMZN", "NFLX", "ETN", "CRDO", "COHR", "GLW", "ANET", "CLS"],
  },
  { tier: 4, label: "Market-wide", tickers: ["SPY", "VIXY"] },
  {
    tier: 5,
    label: "Safer / defensive",
    tickers: ["SCHD", "XOM", "CVX", "COP", "EOG", "SLB", "XLE", "JNJ", "UNH", "LLY", "PG", "KO", "WMT", "COST", "HD", "JPM", "GE", "CAT", "NEE", "LIN"],
  },
  {
    tier: 6,
    label: "Quality / long-term ETFs",
    // Added 2026-12-17 (Ani: "add any other quality long term
    // etfs"); look-through graded in files/lookthrough_grades.py.
    tickers: ["VOO", "SCHG", "QUAL", "MOAT", "DGRO", "AVUV"],
  },
];
export const ALL_TICKERS = TIERS.flatMap((t) => t.tickers);
export const TIER_OF = new Map(ALL_TICKERS.map((tk) => [tk, TIERS.find((t) => t.tickers.includes(tk))!.tier]));
