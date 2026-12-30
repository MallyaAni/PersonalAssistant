// Branch + backtest gate for live-system changes (Ani, 2026-12-29:
// "let it change the live system or repo on a branch and backtest,
// have the backtests be beat properly to merge to live").
//
// Claude (browser chat) has read-only GitHub, so the working shape is:
// Claude proposes, Buddy applies it on a claude/<topic> branch, the
// change is pre-registered here BEFORE any backtest runs, and it can
// only merge to live after it beats its dumb baseline properly —
// after costs, on frozen data, repeated on unseen data — with tests,
// dashboard/desk parity and the secret scan green, and Ani's approval.
// A repair (bug fix) is judged on correctness, not returns; a repair
// that makes a dormant signal fire for the first time is a new signal
// and goes through the full backtest path. One result per proposal:
// a failed backtest cannot be re-run under the same registration —
// retesting means a new pre-registration, so the bar can never move
// after the numbers are seen.

import { z } from "zod";

export const changeKindSchema = z.enum(["repair", "signal", "doctrine"]);
export type ChangeKind = z.infer<typeof changeKindSchema>;

export const backtestResultSchema = z.object({
  candidatePct: z.number(),
  baselinePct: z.number(),
  unseenCandidatePct: z.number().nullable(),
  unseenBaselinePct: z.number().nullable(),
  costsIncluded: z.boolean(),
  frozenData: z.boolean(),
  sampleSize: z.number().int().min(0),
  // t value of the edge over the baseline, counted in dates, not
  // rows. Null on results recorded before this field: they fail.
  tStat: z.number().nullable().default(null),
  testsPass: z.boolean(),
  parityPass: z.boolean(),
  secretScanPass: z.boolean(),
  note: z.string().max(1000),
  runAt: z.string(),
});
export type BacktestResult = z.infer<typeof backtestResultSchema>;

export const changeProposalSchema = z.object({
  id: z.number(),
  title: z.string(),
  branch: z.string(),
  author: z.enum(["Claude", "Buddy"]),
  kind: changeKindSchema,
  activatesSignal: z.boolean(),
  hypothesis: z.string(),
  baseline: z.string(),
  metric: z.string(),
  requiredEdgePp: z.number(),
  sample: z.string(),
  minSample: z.number().int().min(1),
  killCriteria: z.string(),
  registeredAt: z.string(),
  result: backtestResultSchema.nullable(),
  approvedAt: z.string().nullable(),
  mergedAt: z.string().nullable(),
  mergeCommit: z.string().nullable(),
});
export type ChangeProposal = z.infer<typeof changeProposalSchema>;

// An edge smaller than twice its own error is luck until shown
// otherwise. Without this leg a worthless rule clears "unseen edge
// above zero" half the time.
export const MIN_EDGE_T = 2;

export const BRANCH_RE = /^(claude|buddy)\/[a-z0-9][a-z0-9-]*$/;

export type ChangeGateStatus =
  | "registered"
  | "failed"
  | "passed"
  | "approved"
  | "merged";

export interface ChangeGateCheck {
  label: string;
  ok: boolean | null; // null = not run yet
  detail: string;
}

export interface ChangeGateVerdict {
  status: ChangeGateStatus;
  headline: string;
  effectiveKind: ChangeKind;
  edgePp: number | null;
  unseenEdgePp: number | null;
  checks: ChangeGateCheck[];
  canApprove: boolean;
  canMerge: boolean;
}

function pp(n: number): string {
  return `${n >= 0 ? "+" : ""}${n.toFixed(2)}pp`;
}

export function evaluateChangeGate(p: ChangeProposal): ChangeGateVerdict {
  const effectiveKind: ChangeKind =
    p.kind === "repair" && p.activatesSignal ? "signal" : p.kind;
  const r = p.result;
  const edgePp = r ? r.candidatePct - r.baselinePct : null;
  const unseenEdgePp =
    r && r.unseenCandidatePct != null && r.unseenBaselinePct != null
      ? r.unseenCandidatePct - r.unseenBaselinePct
      : null;

  const checks: ChangeGateCheck[] = [
    {
      label: "On a branch, not live",
      ok: BRANCH_RE.test(p.branch),
      detail: p.branch,
    },
    {
      label: "Pre-registered before the backtest",
      ok: r ? p.registeredAt <= r.runAt : null,
      detail: r
        ? `registered ${p.registeredAt.slice(0, 10)}, run ${r.runAt.slice(0, 10)}`
        : "bar is locked before any numbers exist",
    },
  ];

  if (effectiveKind === "repair") {
    checks.push(
      {
        label: "Tests pass",
        ok: r ? r.testsPass : null,
        detail: r ? (r.testsPass ? "green" : "failing") : "not run yet",
      },
      {
        label: "Dashboard and desk match",
        ok: r ? r.parityPass : null,
        detail: r ? (r.parityPass ? "parity green" : "surfaces differ") : "not run yet",
      },
      {
        label: "Secret scan passes",
        ok: r ? r.secretScanPass : null,
        detail: r ? (r.secretScanPass ? "clean" : "blocked") : "not run yet",
      },
    );
  } else {
    checks.push(
      {
        label: `Beats the dumb baseline by ${pp(p.requiredEdgePp)}`,
        ok: edgePp != null ? edgePp >= p.requiredEdgePp : null,
        detail:
          edgePp != null && r
            ? `${pp(edgePp)} (${r.candidatePct.toFixed(2)}% vs ${r.baselinePct.toFixed(2)}%)`
            : "not run yet",
      },
      {
        label: "After costs, on frozen data",
        ok: r ? r.costsIncluded && r.frozenData : null,
        detail: r
          ? `${r.costsIncluded ? "costs in" : "NO costs"}, ${r.frozenData ? "frozen data" : "data not frozen"}`
          : "not run yet",
      },
      {
        label: `Too big to be luck: t at least ${MIN_EDGE_T.toFixed(1)}, counted in dates`,
        ok: r ? r.tStat != null && r.tStat >= MIN_EDGE_T : null,
        detail: r ? (r.tStat != null ? `t ${r.tStat.toFixed(2)}` : "no t value recorded") : "not run yet",
      },
      {
        label: "Repeats on unseen data",
        ok: r ? unseenEdgePp != null && unseenEdgePp > 0 : null,
        detail:
          unseenEdgePp != null
            ? `${pp(unseenEdgePp)} on data the change never saw`
            : r
              ? "no unseen-data run recorded"
              : "not run yet",
      },
      {
        label: `Sample at least ${p.minSample}`,
        ok: r ? r.sampleSize >= p.minSample : null,
        detail: r ? `n=${r.sampleSize}` : "not run yet",
      },
      {
        label: "Tests, parity, secret scan",
        ok: r ? r.testsPass && r.parityPass && r.secretScanPass : null,
        detail: r
          ? [
              r.testsPass ? "tests green" : "tests FAILING",
              r.parityPass ? "parity green" : "parity FAILING",
              r.secretScanPass ? "scan clean" : "scan BLOCKED",
            ].join(" · ")
          : "not run yet",
      },
    );
  }

  checks.push({
    label:
      effectiveKind === "doctrine"
        ? "Your approval (doctrine change)"
        : "Your approval to go live",
    ok: p.approvedAt ? true : null,
    detail: p.approvedAt ? `approved ${p.approvedAt.slice(0, 10)}` : "not approved",
  });

  const gateChecks = checks.slice(0, -1);
  const allPass = r != null && gateChecks.every((c) => c.ok === true);

  let status: ChangeGateStatus;
  let headline: string;
  if (p.mergedAt) {
    status = "merged";
    headline = `Live — merged ${p.mergedAt.slice(0, 10)}${p.mergeCommit ? ` (${p.mergeCommit.slice(0, 8)})` : ""}`;
  } else if (!r) {
    status = "registered";
    headline = "On branch — not live. Backtest not run yet.";
  } else if (!allPass) {
    status = "failed";
    headline =
      effectiveKind === "repair"
        ? "Blocked — checks failing. Does not merge."
        : "Failed the gate — does not merge to live.";
  } else if (p.approvedAt) {
    status = "approved";
    headline = "Passed and approved — clear to merge to live.";
  } else {
    status = "passed";
    headline =
      effectiveKind === "repair"
        ? "Checks green — waiting on your approval."
        : "Beat the baseline properly — waiting on your approval.";
  }

  return {
    status,
    headline,
    effectiveKind,
    edgePp,
    unseenEdgePp,
    checks,
    canApprove: status === "passed",
    canMerge: status === "approved",
  };
}
