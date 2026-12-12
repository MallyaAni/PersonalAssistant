# Instructions for the Codex Agent on Ani's machine — nightly desk grade export (v2, specific)

Give the Codex Agent the text between the lines, exactly as written.

---

You are working on the machine that runs my trading desk (repo: MallyaAni/PersonalAssistant, deploy dir: /home/animallya96/deploy/anios). The desk's nightly job writes its data store at /home/animallya96/deploy/anios/data/market. Set up an automatic nightly export of the desk's grades into the GitHub repo, and run it once now.

Exact paths:
- STORE = /home/animallya96/deploy/anios/data/market
- History source: $STORE/history/*.json — one file per stock, about 94 files, each holding that stock's full grade history (one row per session: date, grade, votes).
- Nightly record source: $STORE/desk/asof=<SESSION>/desk.json, where <SESSION> is the session the nightly just graded, format YYYY-MM-DD.
- Parity file: $STORE/desk/grade_parity.json
- Destination, inside the repo checkout on this machine: exports/grades/, with subfolders exports/grades/history/ and exports/grades/records/.

Steps for each export run:
1. Pre-flight checks — stop and report if any fails:
   - $STORE/history and $STORE/desk both exist.
   - Count the files: ls $STORE/history/*.json | wc -l — record the count.
   - <SESSION> is the date of the newest folder matching $STORE/desk/asof=*.
2. mkdir -p exports/grades/history exports/grades/records
3. cp $STORE/history/*.json exports/grades/history/  (replace previous copies)
4. cp $STORE/desk/asof=<SESSION>/desk.json exports/grades/records/desk-<SESSION>.json — never overwrite an existing records file; if one already exists with different contents, stop and report.
5. cp $STORE/desk/grade_parity.json exports/grades/grade_parity.json
6. Create exports/grades/manifest.json covering EVERY history file: for each one its ticker, number of rows, first date and last date; plus the export timestamp, <SESSION>, and the total file count.
7. git add exports/grades && git commit -m "grades export <SESSION>" && git push

Rules:
- Copy only. Do not modify any desk, grading or trading code. Do not edit the contents of any exported file; manifest.json is the only file you create.
- If anything is missing or a check fails, stop and report exactly what failed. Do not search for substitute files and do not guess alternative locations.

Nightly scheduling: run the same steps automatically every night AFTER the desk's nightly job has finished writing that night's record — attach it to the same scheduler the desk nightly uses, or a cron entry 30 minutes after it. It must run unattended, and a failed push must leave a visible error in the log, never fail silently.

Report back after the one-time run:
- the history file count copied,
- from manifest.json: the earliest first-date and latest last-date across ALL files, and a list of any files whose last date is not <SESSION>,
- the session copied,
- and the full commit hash pushed.

---

Notes for Ani (not part of the text to paste):
- The history files are rewritten by the desk every night with the full history under the current rules, so tonight's copy is the complete backfill — no separate historical pull is needed.
- The nightly records/desk-<SESSION>.json files are the permanent "as the desk said it that night" record, because the history files can be rewritten when the desk's rules change.
- When the first push lands, Buddy pulls the repo, loads the panel, and runs the head-to-head audit (test #55) automatically.
