# Test #148: tone without hindsight (masked rescore)

Registered 2026-12-29 (ET), before any masked score was computed.
Lead decision (Ani: take charge, keep improving; Claude brainstorm idea 3).
Paper only. Nothing live changes on any result; a kill result proposes
removing model-read tone from backtests (forward log only).

## Question
The tone edge (#46: IC 0.031, t 5.37, DeepSeek reader) was measured by a
model that may recognise the company/period and know what happened next.
Does the edge survive when the reader cannot tell which company or year
it is reading?

## Design (frozen)
- Corpus: same 929 EDGAR EX-99.1 releases as #41/#46
  (`tone_layer/inputs/`, text truncated 24,000 chars as the reader does).
- Masking, applied mechanically before rescoring:
  company name/ticker and known product/brand names -> [COMPANY]/[PRODUCT];
  calendar dates/years/quarter labels -> [DATE].
  Financial numbers stay (they are the content tone judges).
- Reader: DeepSeek on Spark, same rubric (release_tone/3), temperature 0,
  same schema/clipping as #46. Only the text changes.
- Primary number: Spearman IC of tone score (mean of guidance, demand,
  pricing, capex) vs 20-session forward return from reaction_date close,
  masked vs unmasked (#46 scores), same releases, same returns.
  Secondary: guidance-only IC; masked-vs-unmasked score correlation;
  stance shares.
- Returns: Yahoo daily closes, reaction_date close to +20 sessions.
  Releases without a full window dropped from both arms identically.
- Kill criteria (Claude's, adopted): masking removes >50% of the IC edge
  -> model-read tone stays out of every backtest, forward log only.
  IC survives >=50% and t>=2 -> tone may stay in backtests, caveat recorded.
  This test can kill tone; it cannot prove it (same seen corpus).
- Row-level output: test-148/rows.csv for Claude recompute.
- One run; masking/scorer scripts committed with results.
