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
export type ChangeGateData = ApiResponse<ActionClient<typeof Actions>, "getChangeGate">;
export type ChangeProposalRow = ChangeGateData["proposals"][number];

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
  // Branch + backtest gate (2026-12-29). The artifact is the control
  // plane (register / record / approve / merge); the static desk is
  // read-only and hides the panel, like the settings editor.
  getChangeGate(args: Record<string, never>): Promise<ChangeGateData>;
  registerChangeProposal(args: {
    title: string;
    branch: string;
    author: "Claude" | "Buddy";
    kind: "repair" | "signal" | "doctrine";
    activatesSignal: boolean;
    hypothesis: string;
    baseline: string;
    metric: string;
    requiredEdgePp: number;
    sample: string;
    minSample: number;
    killCriteria: string;
  }): Promise<{ id: number }>;
  recordBacktestResult(args: {
    id: number;
    candidatePct: number;
    baselinePct: number;
    unseenCandidatePct: number | null;
    unseenBaselinePct: number | null;
    costsIncluded: boolean;
    frozenData: boolean;
    sampleSize: number;
    tStat: number | null;
    testsPass: boolean;
    parityPass: boolean;
    secretScanPass: boolean;
    note: string;
  }): Promise<{ ok: true; status: string; headline: string }>;
  approveChangeProposal(args: { id: number }): Promise<{ ok: true }>;
  markChangeMerged(args: { id: number; mergeCommit: string }): Promise<{ ok: true }>;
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
