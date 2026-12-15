#!/usr/bin/env python3
"""Build the public AniOS documentation site from an allowlist.

Only the documents named in PAGES (plus ADRs and diagram SVGs) are
published. Operational/personal documents (NEXT_SESSION, CHANGELOG,
DEVELOPMENT_GUIDE, RESTORE, trading/, research/, architecture.html)
are deliberately excluded: GitHub Pages sites are public even when the
repository is private. Internal addresses and account identifiers are
redacted from every published page.

Usage: python3 .github/pages/build_site.py [output_dir]   (default _site)
Requires: markdown (pip install markdown)
"""
import html
import pathlib
import re
import shutil
import sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"

# (source path under docs/, nav label, section)
PAGES = [
    ("STATUS.md", "Status", "Start here"),
    ("ARCHITECTURE.md", "Architecture", "System"),
    ("ML_SYSTEM_DESIGN.md", "ML system design", "System"),
    ("MODEL_EVALUATION.md", "Model evaluation", "System"),
    ("DGX_MIGRATION.md", "DGX migration", "System"),
    ("RUNTIME_CAPABILITIES.md", "Runtime capabilities", "System"),
    ("AGENT_CATALOG.md", "Agent catalog", "Agents & tools"),
    ("TOOL_CATALOG.md", "Tool catalog", "Agents & tools"),
    ("RUNS_ARCHITECTURE.md", "Runs", "Agents & tools"),
    ("TASKS_ARCHITECTURE.md", "Tasks", "Agents & tools"),
    ("EVENTS_ARCHITECTURE.md", "Events", "Agents & tools"),
    ("CHECKIN_ARCHITECTURE.md", "Check-ins", "Agents & tools"),
    ("GROUP_CHATS_ARCHITECTURE.md", "Group chats", "Product surfaces"),
    ("DOCUMENT_KNOWLEDGE_ARCHITECTURE.md", "Document knowledge", "Product surfaces"),
    ("BROWSER_ARCHITECTURE.md", "Browser", "Product surfaces"),
    ("SECURITY.md", "Security", "Trust"),
    ("ROADMAP.md", "Roadmap (frozen)", "History"),
]
ADR_DIR = ROOT / "docs" / "adr"
DIAGRAM_DIR = ROOT / "docs" / "diagrams"

REDACTIONS = [
    (re.compile(r"\b172\.16\.8\.\d+\b"), "spark-lan"),
    (re.compile(r"[\w.+-]+@172\.16\.8\.\d+"), "user@spark-lan"),
    (re.compile(r"/home/animallya96\b"), "/home/user"),
    (re.compile(r"/home/sparkuser\b"), "/home/user"),
    (re.compile(r"animallya96@gmail\.com"), "the owner"),
    (re.compile(r"deep-matter@agentmail\.to"), "the system mailbox"),
]

CSS = """
:root{--bg:#0d1117;--panel:#161b22;--ink:#e6edf3;--muted:#9da7b3;--accent:#58a6ff;--line:#30363d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.65 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
header{border-bottom:1px solid var(--line);padding:14px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header .brand{font-weight:700;font-size:20px;color:var(--ink);padding:6px 0}
header .tag{color:var(--muted);font-size:14px}
.mobile-nav{display:none;margin-left:auto}
.mobile-nav summary{cursor:pointer;list-style:none;min-height:44px;display:flex;align-items:center;
padding:10px 16px;border:1px solid var(--line);border-radius:8px;background:var(--panel);
color:var(--ink);font-weight:600}
.mobile-nav summary::-webkit-details-marker{display:none}
.mobile-nav summary:focus-visible,nav a:focus-visible,header .brand:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.mobile-nav .menu{position:absolute;left:0;right:0;top:100%;z-index:20;background:var(--bg);
border-bottom:1px solid var(--line);padding:8px 24px 20px;max-height:75vh;overflow:auto;
box-shadow:0 18px 32px rgba(0,0,0,.45)}
header{position:relative}
.mobile-nav nav{width:auto;padding:0;border-right:none;position:static;height:auto;overflow:visible}
.layout{display:flex;max-width:1280px;margin:0 auto}
nav{width:260px;flex:none;padding:24px;border-right:1px solid var(--line);position:sticky;top:0;height:100vh;overflow:auto}
nav h3,.mobile-nav h3{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em;margin:20px 0 6px}
nav a,.mobile-nav .menu a{display:block;padding:6px 0;color:var(--ink);font-size:14px}
nav a.active,.mobile-nav .menu a.active{color:var(--accent);font-weight:600}
main{flex:1;min-width:0;padding:32px 40px 80px}
main h1{font-size:32px;line-height:1.2}main h2{margin-top:36px;border-bottom:1px solid var(--line);padding-bottom:6px}
code{background:var(--panel);padding:1px 5px;border-radius:4px;font-size:.9em}
pre{background:var(--panel);padding:14px;border-radius:8px;overflow:auto}pre code{background:none;padding:0}
table{border-collapse:collapse;display:block;overflow:auto}th,td{border:1px solid var(--line);padding:6px 10px;text-align:left}
blockquote{border-left:3px solid var(--accent);margin:16px 0;padding:4px 16px;color:var(--muted);background:var(--panel)}
img{max-width:100%;background:#fff;border-radius:8px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:24px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px}
.card h3{margin:0 0 8px}.card p{color:var(--muted);margin:0;font-size:14px}
@media(max-width:820px){
header{padding:10px 16px;gap:10px}header .tag{display:none}
.mobile-nav{display:block}.layout>nav{display:none}main{padding:24px 18px}
.mobile-nav .menu a{padding:11px 4px;font-size:16px;border-bottom:1px solid var(--line)}
.mobile-nav h3{margin:18px 0 4px}main h1{font-size:28px}
}
"""

LANDING = """
<h1>AniOS</h1>
<p><strong>A personal agentic assistant that ran on hardware in one house.</strong>
Two DGX Sparks served every model it used, and the database sat beside them, so
conversations and everything it remembered stayed on those machines. Only two
kinds of traffic left: web searches, screened first so personal facts were not
sent out, and the messages it sent its owner.</p>
<blockquote><strong>Status, December 2026: frozen.</strong> Built and run in
daily use through autumn 2026; development stopped that November. This site is
the accurate record of the system as built, including which numbers are
historical measurements rather than current claims.
<a href="status.html">Read the status page</a>.</blockquote>

<h2>A ten-minute walkthrough</h2>
<ol>
<li><strong>The serving problem.</strong> One model, two small machines, finite
memory: quantisation, KV cache, context length, and tensor parallelism traded
against each other with measurements, not model cards.
<a href="ml-system-design.html">ML system design</a>.</li>
<li><strong>The agent loop.</strong> The model picks tools from a shortlist
assembled per turn; every tool carries a contract (what it changes, whether it
is safe to retry, whether it needs permission), and the loop is bounded by a
clock, a step count, and a repeat guard.
<a href="tool-catalog.html">Tool catalog</a> ·
<a href="agent-catalog.html">Agent catalog</a>.</li>
<li><strong>Memory that can be corrected.</strong> Facts are saved as you talk,
shown back, and deletable; a hard limit removes a suggestion outright rather
than ranking it lower. <a href="architecture.html">Architecture</a>.</li>
<li><strong>Durable work.</strong> Reminders, recurring messages, and agent
runs survive restarts on a queue, with every run inspectable.
<a href="runs-architecture.html">Runs</a> ·
<a href="tasks-architecture.html">Tasks</a>.</li>
<li><strong>Trust boundaries.</strong> Invitation-only accounts, revocable
sessions, per-user ownership derived server-side, and a model that may only
say what something else stated. <a href="security.html">Security</a> ·
<a href="adr/index.html">Decision records</a>.</li>
</ol>

<div class="cards">
<div class="card"><h3>Model serving</h3><p>DeepSeek-V4.1-Flash (EXL3) tensor-parallel
across two DGX Sparks, also serving vision; earlier FP8 and 1M-context
configurations measured and documented as history.</p></div>
<div class="card"><h3>Backend</h3><p>FastAPI with PostgreSQL + pgvector for memory,
conversations and artifacts, and Redis for queues and short-lived state.</p></div>
<div class="card"><h3>Evaluation</h3><p>Blind model comparisons, functional-test ship
gates, and reviewer agents that report only findings they can point to in the
code. <a href="model-evaluation.html">Model evaluation</a>.</p></div>
<div class="card"><h3>Decisions</h3><p>24 architecture decision records, including the
ones that were superseded and why. <a href="adr/index.html">ADR index</a>.</p></div>
</div>

<h2>What it did</h2>
<ul>
<li><strong>Remembered you</strong> — preferences, constraints, corrections.</li>
<li><strong>Searched when needed</strong> — and said so when search found nothing.</li>
<li><strong>Handled pictures</strong> — local generation/editing, photo reading, retrieval by description.</li>
<li><strong>Made keepable things</strong> — editable diagrams, documents, slide decks.</li>
<li><strong>Did things later</strong> — reminders and recurring work on a durable queue.</li>
<li><strong>Worked in group chats</strong> — reading the room, answering when spoken to, keeping private facts private.</li>
<li><strong>Ran agents on its own</strong> — code and security reviewers, a daily self-review that asked before changing anything.</li>
</ul>
<p>Full documents are in the navigation. Operational and personal material is
deliberately not published; see the <a href="status.html">status page</a>.</p>
"""


def slug(src: str) -> str:
    return src[:-3].lower().replace("_", "-") + ".html"


def redact(text: str) -> str:
    for pat, repl in REDACTIONS:
        text = pat.sub(repl, text)
    return text


def nav_html(active: str, prefix: str = "") -> str:
    parts, section = [], None
    for src, label, sec in PAGES:
        if sec != section:
            parts.append(f"<h3>{html.escape(sec)}</h3>")
            section = sec
        cls = ' class="active" aria-current="page"' if slug(src) == active else ""
        parts.append(f'<a{cls} href="{prefix}{slug(src)}">{html.escape(label)}</a>')
    parts.append("<h3>Decisions</h3>")
    cls = ' class="active" aria-current="page"' if active == "adr/index.html" else ""
    parts.append(f'<a{cls} href="{prefix}adr/index.html">ADR index</a>')
    return "\n".join(parts)


def page(title: str, body: str, active: str, prefix: str = "") -> str:
    # Landing title is already "AniOS"; avoid "AniOS · AniOS".
    full_title = title if title == "AniOS" or title.endswith("· AniOS") else f"{title} · AniOS"
    nav = nav_html(active, prefix)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title><style>{CSS}</style></head>
<body>
<header><a class="brand" href="{prefix}index.html">AniOS</a>
<span class="tag">A personal agentic assistant on two DGX Sparks · frozen November 2026</span>
<details class="mobile-nav"><summary aria-label="Open navigation menu">☰ Menu</summary>
<div class="menu"><nav aria-label="Documentation">{nav}</nav></div></details></header>
<div class="layout"><nav aria-label="Documentation">{nav}</nav><main>{body}</main></div>
</body></html>
"""


def rewrite_links(md_text: str, adr: bool = False) -> str:
    """Point intra-doc links at published pages; unlink the rest."""
    published = {src: slug(src) for src, _, _ in PAGES}
    adrs = {p.name: p.name[:-3] + ".html" for p in ADR_DIR.glob("*.md")}

    def sub(m):
        label, target = m.group(1), m.group(2).strip()
        base = target.split("#")[0].split("/")[-1]
        anchor = "#" + target.split("#", 1)[1] if "#" in target else ""
        if target.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        if base in published:
            return f"[{label}]({'../' if adr else ''}{published[base]}{anchor})"
        if base in adrs:
            return f"[{label}]({'' if adr else 'adr/'}{adrs[base]}{anchor})"
        if base.endswith(".svg"):
            return f"[{label}]({'../' if adr else ''}diagrams/{base})"
        return label  # unpublished target: keep the words, drop the link

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", sub, md_text)


def render(src_path: pathlib.Path, adr: bool = False) -> str:
    text = redact(src_path.read_text(errors="ignore"))
    text = rewrite_links(text, adr=adr)
    return markdown.markdown(
        text, extensions=["tables", "fenced_code", "toc", "sane_lists"]
    )


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "adr").mkdir(parents=True)
    (OUT / "diagrams").mkdir(parents=True)

    (OUT / "index.html").write_text(page("AniOS", LANDING, "index.html"))
    for src, label, _ in PAGES:
        body = render(ROOT / "docs" / src)
        (OUT / slug(src)).write_text(page(label, body, slug(src)))

    adr_rows = []
    for p in sorted(ADR_DIR.glob("*.md")):
        text = p.read_text(errors="ignore")
        title = text.split("\n", 1)[0].lstrip("# ").strip()
        status_m = re.search(r"## Status\s*\n+([^\n]+)", text)
        status = status_m.group(1).strip() if status_m else ""
        out_name = p.name[:-3] + ".html"
        (OUT / "adr" / out_name).write_text(
            page(title, render(p, adr=True), "adr/index.html", prefix="../")
        )
        adr_rows.append(
            f'<tr><td><a href="{out_name}">{html.escape(title)}</a></td>'
            f"<td>{html.escape(status[:110])}</td></tr>"
        )
    adr_index = (
        "<h1>Architecture decision records</h1><p>Every significant choice, "
        "including superseded ones and why they changed.</p>"
        "<table><tr><th>Decision</th><th>Status</th></tr>"
        + "".join(adr_rows)
        + "</table>"
    )
    (OUT / "adr" / "index.html").write_text(
        page("ADR index", adr_index, "adr/index.html", prefix="../")
    )

    for svg in DIAGRAM_DIR.glob("*.svg"):
        shutil.copy(svg, OUT / "diagrams" / svg.name)

    print(f"site built at {OUT}: {len(list(OUT.rglob('*.html')))} pages")


if __name__ == "__main__":
    main()
