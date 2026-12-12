// The single data contract for the stock dashboard UI.
//
// The artifact dashboard and the DeepMatter desk render the exact same
// DashboardApp component. They differ only in the adapter behind this
// interface: the artifact calls its server actions; the desk reads the
// published snapshot and the Access-gated live worker. Response shapes
// are derived from the server actions' zod schemas (type-only import,
// erased at bundle time), so there is one contract definition and the
// desk adapter is compile-checked against the artifact's payloads.

import { createContext, useContext } from "react";
import type { ActionClient, ApiResponse } from "@hatch/space-sdk/client";
import type { Actions } from "../server/src/actions";

export type DashboardData = ApiResponse<ActionClient<typeof Actions>, "getDashboard">;
export type TickerDetail = ApiResponse<ActionClient<typeof Actions>, "getTickerDetail">;
export type IntradayData = ApiResponse<ActionClient<typeof Actions>, "getIntraday">;
export type LiveSessionData = ApiResponse<ActionClient<typeof Actions>, "getLiveSession">;

export interface DashboardApi {
  getDashboard(args: Record<string, never>): Promise<DashboardData>;
  getTickerDetail(args: { ticker: string }): Promise<TickerDetail>;
  getIntraday(args: { ticker: string }): Promise<IntradayData>;
  getLiveSession(args: { ticker: string }): Promise<LiveSessionData>;
  updateSettings(args: {
    ticker: string;
    shares: number | null;
    entryPrice: number | null;
    levels?: TickerDetail["levels"];
  }): Promise<{ ok: true }>;
  refreshDashboard(args: Record<string, never>): Promise<{
    ok: boolean;
    updated: number;
    failed: string[];
    refreshedAt: string;
  }>;
  refreshPrices(args: Record<string, never>): Promise<{
    ok: boolean;
    updated: number;
    failed: string[];
    refreshedAt: string;
  }>;
  refreshSources(args: Record<string, never>): Promise<{
    ok: true;
    refreshedAt: string;
    deskCapturedAt: string | null;
  }>;
}

export interface DashboardCapabilities {
  // The artifact persists Ani's levels/settings edits; the static desk
  // is read-only, so it hides the editor instead of faking a save.
  editableSettings: boolean;
}

export interface DashboardRuntime {
  api: DashboardApi;
  capabilities: DashboardCapabilities;
}

const DashboardRuntimeContext = createContext<DashboardRuntime | null>(null);

export const DashboardRuntimeProvider = DashboardRuntimeContext.Provider;

export function useDashboardRuntime(): DashboardRuntime {
  const runtime = useContext(DashboardRuntimeContext);
  if (!runtime) throw new Error("DashboardApp must be rendered inside DashboardRuntimeProvider");
  return runtime;
}

export function useDashboardApi(): DashboardApi {
  return useDashboardRuntime().api;
}
