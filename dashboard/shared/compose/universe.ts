// Watchlist universe (tiers), shared by artifact server and desk.
export const TIERS: { tier: number; label: string; tickers: string[] }[] = [
  { tier: 1, label: "Holdings & context", tickers: ["IREN", "QQQ"] },
  { tier: 2, label: "Neoclouds", tickers: ["CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"] },
  {
    tier: 3,
    label: "Big tech · AI · semis · memory",
    tickers: ["NVDA", "MSFT", "GOOGL", "META", "AMD", "AVGO", "ORCL", "PLTR", "MU", "WDC", "STX", "SNDK", "TSM", "ASML", "LRCX", "AMAT", "KLAC", "SNPS", "CDNS", "ARM", "AAPL", "ETN", "CRDO", "COHR", "ANET", "CLS"],
  },
  { tier: 4, label: "Macro", tickers: ["SPY", "VIXY"] },
  {
    tier: 5,
    label: "Defensive / safe plays",
    tickers: ["SCHD", "XOM", "CVX", "COP", "EOG", "SLB", "XLE", "JNJ", "UNH", "LLY", "PG", "KO", "WMT", "COST", "HD", "JPM", "GE", "CAT", "NEE", "LIN"],
  },
];
export const ALL_TICKERS = TIERS.flatMap((t) => t.tickers);
export const TIER_OF = new Map(ALL_TICKERS.map((tk) => [tk, TIERS.find((t) => t.tickers.includes(tk))!.tier]));
