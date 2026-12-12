// Minimal structural inputs for the shared composition layer. The
// artifact server passes its full snapshot/bar objects; the desk
// adapter passes snapshot-file rows. Only the fields composition
// actually reads are named here, so neither host duplicates logic to
// satisfy the other's storage shape.

export type ExtSession = "pre" | "regular" | "post" | "overnight" | "closed";

export interface PriceSnapshot {
  ticker: string;
  price: number | null;
  extPrice: number | null;
  extSession: string | null;
  extAsOf: string | null;
}

export interface BarLike {
  date: string;
  close: number | null;
}
