# AniOS status

**2026-12-14: frozen.** AniOS, a personal agentic assistant running on two
DGX Sparks in one house, was built and run in daily use through autumn 2026.
Development stopped in November 2026 (last code change 2026-11-06).

## Where things live

- This code: branch `archive/pre-stock-system-2026-12-12` of the
  PersonalAssistant repository. Documentation fixes and the public
  documentation site are prepared on `docs/anios-staleness-fix-2026-12-14`.
- Repository `main`: a separate trading system built afterwards.
  deep-matter.com serves that system's desk, not AniOS.
- Documentation site: built by GitHub Actions
  (`.github/pages/build_site.py`). The landing page is a presentation
  summary; every document under `docs/` is published behind it, with
  secrets, internal addresses, and personal identifiers redacted in the
  rendering.

## What is accurate, and what is history

- Architecture, agent/tool contracts, memory, runs, security, and the ADRs
  describe the system as built.
- Model-serving numbers in `ML_SYSTEM_DESIGN.md` and `MODEL_EVALUATION.md`
  are measurements of the configurations named in those documents. The final
  runtime was DeepSeek-V4.1-Flash-1017 (EXL3, tensor-parallel 2,
  `max_model_len` 262,144) also serving vision; earlier FP8, 1M-context, and
  separate-vision-model numbers were not re-measured for it.
- `NEXT_SESSION.md`, `CHANGELOG.md`, and `ROADMAP.md` are frozen historical
  records, not current status.

## Published in full

The site publishes the complete documentation, including historical
records, labelled as such. Internal network addresses, personal
identifiers, and any credential-shaped strings are redacted in the
rendered pages.
