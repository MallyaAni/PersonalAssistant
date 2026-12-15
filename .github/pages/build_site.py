#!/usr/bin/env python3
"""Build the AniOS documentation site.

The landing page is a presentation surface: the system in one read,
written for a peer engineer. Depth is preserved behind it - every
markdown document under docs/ is published, organized by section, and
the previous architecture.html is kept complete as architecture-full.html.
Frozen/historical banners mark documents that are records of their time.
Only true secrets/credentials are redacted, plus internal addresses,
personal emails and home paths in the rendered site.

Usage: python3 .github/pages/build_site.py [output_dir]   (default _site)
Requires: markdown (pip install markdown)
"""
import html
import json
import pathlib
import posixpath
import re
import shutil
import sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
REPO_BLOB = "https://github.com/MallyaAni/PersonalAssistant/blob/docs/anios-staleness-fix-2026-12-14/"

# Curated core documents, in reading order: (source, label, section)
CORE = [
    ("STATUS.md", "Status", "Start here"),
    ("ARCHITECTURE.md", "Architecture", "System"),
    ("ML_SYSTEM_DESIGN.md", "ML system design", "System"),
    ("MODEL_EVALUATION.md", "Model evaluation", "System"),
    ("DGX_MIGRATION.md", "DGX migration", "System"),
    ("RUNTIME_CAPABILITIES.md", "Runtime capabilities", "System"),
    ("AGENT_PLATFORM_PLAN.md", "Agent platform plan", "Agents & tools"),
    ("AGENT_CATALOG.md", "Agent catalog", "Agents & tools"),
    ("TOOL_CATALOG.md", "Tool catalog", "Agents & tools"),
    ("RUNS_ARCHITECTURE.md", "Runs", "Agents & tools"),
    ("TASKS_ARCHITECTURE.md", "Tasks", "Agents & tools"),
    ("EVENTS_ARCHITECTURE.md", "Events", "Agents & tools"),
    ("CHECKIN_ARCHITECTURE.md", "Check-ins", "Agents & tools"),
    ("ROUTER_ARCHITECTURE_OPTIONS.md", "Router options", "Agents & tools"),
    ("GROUP_CHATS_ARCHITECTURE.md", "Group chats", "Product surfaces"),
    ("DOCUMENT_KNOWLEDGE_ARCHITECTURE.md", "Document knowledge", "Product surfaces"),
    ("BROWSER_ARCHITECTURE.md", "Browser", "Product surfaces"),
    ("MARKET_SLICE_1_REVIEW.md", "Market slice review", "Product surfaces"),
    ("SECURITY.md", "Security", "Trust"),
    ("DEVELOPMENT_GUIDE.md", "Development guide", "Operations & history"),
    ("RESTORE.md", "Restore", "Operations & history"),
    ("ROADMAP.md", "Roadmap (frozen)", "Operations & history"),
    ("CHANGELOG.md", "Changelog (frozen)", "Operations & history"),
    ("NEXT_SESSION.md", "Session handoff (frozen)", "Operations & history"),
    ("TRADING_ROADMAP.md", "Trading roadmap (frozen)", "Operations & history"),
]
CORE_SRC = {src for src, _, _ in CORE}
# Documents that are records of their time: banner on the rendered page.
HISTORICAL = {
    "NEXT_SESSION.md", "CHANGELOG.md", "ROADMAP.md", "TRADING_ROADMAP.md",
    "MARKET_SLICE_1_REVIEW.md", "ROUTER_ARCHITECTURE_OPTIONS.md",
    "AGENT_PLATFORM_PLAN.md",
}

REDACTIONS = [
    # true secrets first
    (re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"), "[redacted]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._-]{20,}"), r"\1[redacted]"),
    (re.compile(r"(?i)\b(password|passwd)\s*[:=]\s*[\"']?[^\s\"']+"), r"\1=[redacted]"),
    # internal addresses / personal identifiers in rendered site
    (re.compile(r"[\w.+-]+@172\.16\.8\.\d+"), "user@spark-lan"),
    (re.compile(r"172\.16\.8\.\d+"), "spark-lan"),
    (re.compile(r"192\.168\.\d+\.\d+"), "lan-host"),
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
header{border-bottom:1px solid var(--line);padding:14px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap;position:sticky;top:0;z-index:30;background:var(--bg)}
header .brand{font-weight:700;font-size:20px;color:var(--ink);padding:6px 0}
header .tag{color:var(--muted);font-size:14px}
header .top-links{margin-left:auto;display:flex;gap:16px;font-size:14px}
.mobile-nav{display:none}
.mobile-nav summary{cursor:pointer;list-style:none;min-height:44px;display:flex;align-items:center;
padding:10px 16px;border:1px solid var(--line);border-radius:8px;background:var(--panel);
color:var(--ink);font-weight:600}
.mobile-nav summary::-webkit-details-marker{display:none}
.mobile-nav summary:focus-visible,nav a:focus-visible,header .brand:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.mobile-nav .menu{position:absolute;left:0;right:0;top:100%;z-index:20;background:var(--bg);
border-bottom:1px solid var(--line);padding:8px 24px 28px;max-height:calc(100dvh - 72px);overflow:auto;overscroll-behavior:contain;
box-shadow:0 18px 32px rgba(0,0,0,.45)}
.mobile-nav nav{width:auto;padding:0;border-right:none;position:static;height:auto;overflow:visible}
.layout{display:flex;max-width:1280px;margin:0 auto}
nav{width:270px;flex:none;padding:24px;border-right:1px solid var(--line);position:sticky;top:65px;height:calc(100vh - 65px);overflow:auto}
nav h3,.mobile-nav h3{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em;margin:20px 0 6px}
nav a,.mobile-nav .menu a{display:block;padding:5px 0;color:var(--ink);font-size:14px}
nav a.active,.mobile-nav .menu a.active{color:var(--accent);font-weight:600}
nav details{margin:4px 0}nav summary{cursor:pointer;color:var(--muted);font-size:13px;padding:5px 0}
main{flex:1;min-width:0;padding:32px 40px 80px}
main h1{font-size:32px;line-height:1.2}main h2{margin-top:36px;border-bottom:1px solid var(--line);padding-bottom:6px}
code{background:var(--panel);padding:1px 5px;border-radius:4px;font-size:.9em;word-break:break-word}
pre{background:var(--panel);padding:14px;border-radius:8px;overflow:auto}pre code{background:none;padding:0}
.table-wrap{overflow-x:auto;margin:16px 0;border:1px solid var(--line);border-radius:8px;
background:linear-gradient(to right,var(--bg) 30%,transparent),linear-gradient(to left,var(--bg) 30%,transparent) 100% 0,radial-gradient(farthest-side at 0 50%,rgba(88,166,255,.35),transparent),radial-gradient(farthest-side at 100% 50%,rgba(88,166,255,.35),transparent) 100% 0;
background-repeat:no-repeat;background-size:40px 100%,40px 100%,14px 100%,14px 100%;background-attachment:local,local,scroll,scroll;
scrollbar-width:thin;scrollbar-color:var(--accent) var(--panel)}
.table-wrap::-webkit-scrollbar{height:10px}.table-wrap::-webkit-scrollbar-thumb{background:var(--accent);border-radius:5px}
.table-wrap::-webkit-scrollbar-track{background:var(--panel)}
table{border-collapse:collapse;width:max-content;min-width:100%;font-size:14px}
th,td{border:1px solid var(--line);padding:6px 10px;text-align:left;max-width:300px;overflow-wrap:anywhere;vertical-align:top}
th:first-child,td:first-child{max-width:230px}td code{word-break:break-all}
blockquote{border-left:3px solid var(--accent);margin:16px 0;padding:4px 16px;color:var(--muted);background:var(--panel)}
img{max-width:100%;background:#fff;border-radius:8px}
.crumbs{color:var(--muted);font-size:13px;margin-bottom:18px}
.banner{border:1px solid var(--accent);background:var(--panel);border-radius:8px;padding:12px 16px;margin:0 0 24px;font-size:14px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:24px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px}
.card h3{margin:0 0 8px}.card p{color:var(--muted);margin:0;font-size:14px}
figure.diagram{margin:24px 0;border:1px solid var(--line);border-radius:8px;overflow:hidden}figure.diagram .zoom{display:block;width:100%;padding:0;border:0;background:#fff;cursor:zoom-in}figure.diagram img{width:100%;display:block}figure.diagram.zoomed{overflow:auto;max-height:85vh}figure.diagram.zoomed .zoom{width:1100px;max-width:none;cursor:zoom-out}.scroll-hint{display:none;color:var(--muted);font-size:13px;margin:0 0 6px}@media(max-width:820px){.scroll-hint{display:block}}
input[type=search]{width:100%;padding:12px 14px;border-radius:8px;border:1px solid var(--line);
background:var(--panel);color:var(--ink);font-size:16px}
.result{padding:12px 0;border-bottom:1px solid var(--line)}.result p{color:var(--muted);margin:4px 0;font-size:14px}
.lede{font-size:19px;line-height:1.6;color:var(--ink);max-width:42em}
.meta{color:var(--muted);font-size:14px;margin:0 0 28px}
main p,main li{max-width:46em}
figcaption{color:var(--muted);font-size:13px;padding:10px 14px;border-top:1px solid var(--line)}
figure.diagram{margin:24px 0}
.decisions li{margin:10px 0}
@media print{header,nav,.mobile-nav{display:none}body{background:#fff;color:#111}
main{padding:0}a{color:#111}figure.diagram,table{break-inside:avoid}}
@media(max-width:820px){
header{padding:10px 16px;gap:10px}header .tag{display:none}header .top-links{display:none}
.mobile-nav{display:block;margin-left:auto}.layout>nav{display:none}main{padding:24px 18px}
.mobile-nav .menu a{padding:11px 4px;font-size:16px;border-bottom:1px solid var(--line)}
.mobile-nav h3{margin:18px 0 4px}main h1{font-size:28px}
}
"""


def redact(text: str) -> str:
    for pat, repl in REDACTIONS:
        text = pat.sub(repl, text)
    return text


def out_path(src_rel: str) -> str:
    """docs-relative markdown path -> site-relative html path."""
    p = pathlib.PurePosixPath(src_rel)
    if len(p.parts) == 1:
        return p.stem.lower().replace("_", "-") + ".html"
    return str(p.with_suffix(".html"))


def title_of(text: str, src_rel: str) -> str:
    for line in text.splitlines()[:40]:
        if line.startswith("# "):
            return line[2:].strip().strip("*`")[:120]
    return pathlib.PurePosixPath(src_rel).stem.replace("_", " ").replace("-", " ").title()


def section_of(src_rel: str) -> str:
    for src, _, sec in CORE:
        if src == src_rel:
            return sec
    top = src_rel.split("/")[0]
    return {
        "adr": "Decisions",
        "trading": "Trading",
        "research": "Research",
        "diagrams": "Diagrams",
    }.get(top, "Documents")


# ---- inventory -------------------------------------------------------------
ALL_MD = sorted(
    str(p.relative_to(DOCS)).replace("\\", "/") for p in DOCS.rglob("*.md")
)
PAGES = {}  # src_rel -> dict(out, title, section, label)
for src in ALL_MD:
    text = (DOCS / src).read_text(errors="ignore")
    label = next((lbl for s, lbl, _ in CORE if s == src), None)
    PAGES[src] = {
        "out": out_path(src),
        "title": label or title_of(text, src),
        "section": section_of(src),
        "text": text,
    }
# unique titles: append section on collision
seen = {}
for src, info in PAGES.items():
    t = info["title"]
    if t in seen and seen[t] != src:
        info["title"] = f"{t} ({info['section']})"
    seen[info["title"]] = src


def rel_link(from_out: str, to_out: str) -> str:
    return posixpath.relpath(to_out, posixpath.dirname(from_out) or ".")


def nav_html(active_out: str, from_out: str) -> str:
    def a(to, label):
        cls = ' class="active" aria-current="page"' if to == active_out else ""
        return f'<a{cls} href="{rel_link(from_out, to)}">{html.escape(label)}</a>'

    parts = ["<h3>Start here</h3>", a("index.html", "Overview"),
             a("architecture-full.html", "Architecture (full)"),
             a("search.html", "Search"), a("all-documents.html", "All documents")]
    section = None
    for src, label, sec in CORE:
        if sec != section:
            if sec != "Start here":
                parts.append(f"<h3>{html.escape(sec)}</h3>")
            section = sec
        parts.append(a(PAGES[src]["out"], label))
    parts.append("<h3>Decisions</h3>")
    parts.append(a("adr/index.html", "ADR index"))
    adr_links = "".join(
        a(PAGES[s]["out"], PAGES[s]["title"])
        for s in ALL_MD if s.startswith("adr/")
    )
    open_attr = " open" if active_out.startswith("adr/") else ""
    parts.append(f"<details{open_attr}><summary>All decision records</summary>{adr_links}</details>")
    parts.append("<h3>Diagrams</h3>")
    parts.append(a("diagrams/index.html", "All diagrams"))
    parts.append("<h3>Trading</h3>")
    for s in ALL_MD:
        if s.startswith("trading/"):
            parts.append(a(PAGES[s]["out"], PAGES[s]["title"]))
    parts.append("<h3>Research & evaluations</h3>")
    parts.append(a("research/index.html", "Research index"))
    parts.append(a("evals/index.html", "Model evaluations"))
    # siblings in current directory, when small enough to be useful
    cur_dir = posixpath.dirname(active_out)
    siblings = [s for s in ALL_MD if posixpath.dirname(PAGES[s]["out"]) == cur_dir]
    if 1 < len(siblings) <= 40 and cur_dir:
        parts.append("<h3>In this section</h3>")
        for s in siblings:
            parts.append(a(PAGES[s]["out"], PAGES[s]["title"]))
    return "\n".join(parts)


def page(title: str, body: str, active_out: str, crumbs: str = "") -> str:
    full_title = title if title == "AniOS" or title.endswith("· AniOS") else f"{title} · AniOS"
    nav = nav_html(active_out, active_out)
    home = rel_link(active_out, "index.html")
    search = rel_link(active_out, "search.html")
    alldocs = rel_link(active_out, "all-documents.html")
    crumb_html = f'<p class="crumbs">{crumbs}</p>' if crumbs else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title><style>{CSS}</style></head>
<body>
<header><a class="brand" href="{home}">AniOS</a>
<span class="tag">A personal agentic assistant on two DGX Sparks · frozen November 2026</span>
<span class="top-links"><a href="{search}">Search</a><a href="{alldocs}">All documents</a></span>
<details class="mobile-nav"><summary aria-label="Open navigation menu">☰ Menu</summary>
<div class="menu"><nav aria-label="Documentation">{nav}</nav></div></details></header>
<div class="layout"><nav aria-label="Documentation">{nav}</nav><main>{crumb_html}{body}</main></div>
</body></html>
"""


def rewrite_links(md_text: str, src_rel: str) -> str:
    """Resolve relative links against the source document's location."""
    src_dir = posixpath.dirname(src_rel)
    from_out = PAGES[src_rel]["out"]

    def sub(m):
        label, target = m.group(1), m.group(2).strip().strip("<>")
        if target.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        path, _, anchor = target.partition("#")
        anchor = "#" + anchor if anchor else ""
        if not path:
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(src_dir, path))
        if resolved in PAGES:
            return f"[{label}]({rel_link(from_out, PAGES[resolved]['out'])}{anchor})"
        if resolved.startswith("diagrams/") and resolved.endswith((".svg", ".mmd")):
            return f"[{label}]({rel_link(from_out, resolved)}{anchor})"
        if resolved.startswith("evals/"):
            return f"[{label}]({rel_link(from_out, resolved)}{anchor})"
        if resolved == "architecture.html":
            return f"[{label}]({rel_link(from_out, 'architecture-full.html')}{anchor})"
        # anything else (code, data files): link to the repository copy
        repo_path = "docs/" + resolved if not resolved.startswith("../") else resolved[3:]
        return f"[{label}]({REPO_BLOB}{repo_path}{anchor})"

    return re.sub(r"(!?\[[^\]]*\])\(([^)]+)\)", sub, md_text)


def render(src_rel: str) -> str:
    text = redact(PAGES[src_rel]["text"])
    text = rewrite_links(text, src_rel)
    # a wrapped "(vLLM\n#50925)" is an issue reference, not a heading:
    # join it to the previous line, then escape any remaining line-start ref
    text = re.sub(r"(\S)\n#(\d+\))", r"\1 #\2", text)
    text = re.sub(r"^#(\d)", r"\\#\1", text, flags=re.M)
    body = markdown.markdown(
        text, extensions=["tables", "fenced_code", "toc", "sane_lists"]
    )
    # wide tables scroll inside their own container, never the page
    body = body.replace("<table>", '<div class="table-wrap"><table>')
    body = body.replace("</table>", "</table></div>")
    # no space before punctuation after inline code/links/emphasis
    body = re.sub(r"(</(?:code|a|strong|em)>)\s+([.,;:!?])", r"\1\2", body)
    banner = ""
    if src_rel in HISTORICAL or src_rel.startswith(("research/", "trading/")):
        banner = (
            '<div class="banner"><strong>Historical record.</strong> '
            "AniOS development stopped in November 2026; this document is "
            "kept as written at the time, with stale serving claims "
            "corrected on the <a href=\""
            + rel_link(PAGES[src_rel]["out"], "status.html")
            + '">status page</a>.</div>'
        )
    return banner + body


def architecture_full() -> str:
    """Previous architecture.html, unchanged except stale-information fixes."""
    t = (DOCS / "architecture.html").read_text(errors="ignore")
    t = redact(t)
    # sticky section strip must be opaque: body text showed through it
    t = t.replace(
        "background:color-mix(in srgb,var(--ground) 92%,transparent);\n     backdrop-filter:blur(8px);",
        "background:var(--ground);",
    )
    # diagram node labels clipped at box edges in the rendered SVGs
    t = t.replace(
        "</style>",
        ".canvas foreignObject{overflow:visible}"
        ".canvas .label,.canvas .nodeLabel{overflow:visible}"
        ".hist-note{color:var(--muted);font-size:.82rem;margin:.6rem 0 0}"
        "</style>",
        1,
    )
    # per-diagram historical caption: internals predate the final runtime
    t = re.sub(
        r'(<section class="d" id="[^"]+" data-diagram>\s*<header class="dh">)',
        r'\1<p class="hist-note"><strong>Historical diagram.</strong> '
        r"Labels inside predate the final runtime (DeepSeek-V4.1-Flash-1017 "
        r"EXL3, vision on the same server); read model names as of the "
        r"diagram's date.</p>",
        t,
    )
    # stale: title/eyebrow present it as current
    t = t.replace(
        "<title>AniOS architecture &mdash; current diagrams</title>",
        "<title>AniOS architecture — frozen November 2026</title>",
    )
    t = t.replace(
        "AniOS &middot; canonical suite &middot; 33 diagrams synchronized",
        "AniOS &middot; canonical suite &middot; 33 diagrams &middot; frozen November 2026",
    )
    # stale: evals link target is the published evals page (same path, kept).
    # Insert frozen-status + full-docs bar after <body><div class="wrap">
    bar = """
<div style="border:1px solid var(--accent);background:var(--accent-soft);border-radius:10px;
padding:14px 18px;margin:0 0 28px;font-size:.95rem">
<strong>Status, December 2026: frozen.</strong> AniOS was built and run in daily
use through autumn 2026; development stopped that November, and
deep-matter.com now serves a trading desk rather than this system. The final
runtime was DeepSeek-V4.1-Flash-1017 (EXL3, tensor-parallel across two DGX
Sparks, 262,144-token context), also serving vision; earlier FP8, separate
Qwen3-VL vision, and 1M-context configurations below are historical
measurements; each diagram below carries a historical caption saying so. Everything else on this
page is the previous documentation as written.
<br><br>
<strong>All documentation:</strong>
<a href="all-documents.html">every document</a> ·
<a href="search.html">search</a> ·
<a href="architecture.html">architecture</a> ·
<a href="index.html">overview</a> ·
<a href="ml-system-design.html">ML system design</a> ·
<a href="agent-catalog.html">agent catalog</a> ·
<a href="tool-catalog.html">tool catalog</a> ·
<a href="adr/index.html">decision records</a> ·
<a href="diagrams/index.html">diagrams</a> ·
<a href="research/index.html">research</a> ·
<a href="evals/index.html">evaluations</a> ·
<a href="status.html">status</a>
</div>
"""
    t = t.replace('<div class="wrap">', '<div class="wrap">' + bar, 1)
    # point the previous page's document links at the published pages
    def fix(m):
        href = m.group(1)
        path, _, anchor = href.partition("#")
        anchor = "#" + anchor if anchor else ""
        if path in PAGES:
            return f'href="{PAGES[path]["out"]}{anchor}"'
        if path.startswith("../"):
            return f'href="{REPO_BLOB}{path[3:]}{anchor}"'
        return m.group(0)
    t = re.sub(r'href="([^"]+\.md(?:#[^"]*)?)"', fix, t)
    return t


def landing() -> str:
    """Presentation landing: the system in one read, depth behind it."""
    body = """
<h1>AniOS</h1>
<p class="meta">Personal agentic assistant, self-hosted on two DGX Sparks ·
built and run in daily use, autumn 2026 · frozen November 2026</p>
<p class="lede">AniOS is a personal assistant that runs on hardware in one
house. Two DGX Sparks serve the main model; PostgreSQL and Redis run on one
of them, and image generation runs on a desktop GPU in the same house. No
conversation is sent to a model provider. Three things do leave: screened
web-search queries, browser traffic carried by a Cloudflare tunnel, and
iMessages, which travel through Apple.</p>
<p>It was a working system, not a demo: browser and iMessage surfaces, typed
long-term memory, search across past conversations, image generation and
editing, diagrams and decks as editable artifacts, scheduled work, group
chats, and reviewer agents run through the durable-run runtime. This page is the design in one read.
The full record - 341 documents, 33 diagrams, 24 decision-record files - is
linked throughout and indexed under
<a href="all-documents.html">All documents</a>.</p>

<figure class="diagram" id="hero-diagram"><button class="zoom" type="button"
aria-label="Zoom system diagram" onclick="document.getElementById('hero-diagram').classList.toggle('zoomed')">
<img src="diagrams/anios-system.svg" alt="AniOS system diagram"></button>
<figcaption>System overview; diagram labels predate the final runtime
(see Model serving). Tap to zoom in place, tap again to fit.
All 33 diagrams: <a href="diagrams/index.html">Diagrams</a>.</figcaption>
</figure>

<h2>Constraints that shaped the design</h2>
<ul>
<li><strong>No model provider.</strong> Every model that reads the owner's
words runs locally. That single constraint drives the serving design, the
memory arithmetic, and most of the tradeoffs below.</li>
<li><strong>Fixed, small hardware.</strong> Two GB10 nodes, 121.7 GiB unified
memory each, 273 GB/s memory bandwidth (see Model serving for what that
forces). Over-allocating GPU memory hangs a node outright, so headroom is a
safety margin, not an optimization.</li>
<li><strong>One household, real use.</strong> Latency is judged against a
person waiting for a reply, not a benchmark. Admission control, caching, and
degradation behavior are sized for that.</li>
<li><strong>Decisions are recorded.</strong> Serving flags, thresholds, and
architecture choices carry what was measured, what was rejected, and what
would change the decision. Superseded records stay, labeled.</li>
</ul>

<h2>Architecture</h2>
<p>FastAPI backend; PostgreSQL with pgvector for memory, conversations, and
artifacts; Redis for queues and short-lived state. A React console and an
iMessage bridge are the surfaces; the database and Redis listen on loopback
and are not directly reachable from outside. Each model role sits behind one
OpenAI-compatible boundary and is configured independently, so a role can
move to a different model without touching callers
(<a href="adr/0008-provider-neutral-inference-boundary.html">ADR 0008</a>).</p>
<p>A plain first message costs four model calls: embedding, routing, reply,
and a classifier that decides whether anything said is worth remembering.
Follow-ups and extra tool steps add calls. Context is assembled under token
budgets - recent window, rolling digest, matched memories, and retrieved
evidence when search or recall runs - rather than concatenated whole, which
keeps prompts bounded and prefix-cache friendly. Detail:
<a href="architecture.html">Architecture</a>,
<a href="architecture-full.html">full architecture document</a>.</p>

<h2>Model serving</h2>
<p>Final runtime: <strong>DeepSeek-V4.1-Flash-1017</strong>, EXL3 at
2.75 bits per weight, tensor-parallel across both Sparks under vLLM,
262,144-token context, also serving vision. Embeddings are
nomic-embed-text-v1.5 with an aligned image embedder; reranking is a CPU
cross-encoder; image generation is FLUX.2 Klein 9B on a desktop GPU, unavailable when
that machine is off.</p>
<p>The serving history is where the engineering is. The predecessor
DeepSeek-V4-Flash is a 284B-total, 13B-active MoE, which is what 273 GB/s
can decode at conversational speed; a dense Gemma 4 31B at NVFP4 measured
7 tok/s, because a dense model streams every weight per token. V4-Flash was
chosen by blind read-off and a judge harness, then kept because an answer in
about 11 seconds beats a slightly better one in 50 to 90. Earlier
configurations - DeepSeek-V4-Flash FP8, a separate Qwen3-VL-8B vision model,
1M then 393,216 context - are measured history, labeled as such, and were
not re-measured for the final runtime. The table below is that historical
FP8 configuration unless a row says otherwise.</p>
<p class="scroll-hint">Scroll the table sideways for the tradeoff column.</p>
<div class="table-wrap"><table>
<tr><th>Decision</th><th>Measured basis</th><th>Tradeoff</th></tr>
<tr><td>Tensor-parallel 2, not pipeline (historical FP8)</td><td>~149 GiB loaded fits neither 121.7 GiB node alone</td><td>Both nodes stream weights per token; pipeline would idle one per stage</td></tr>
<tr><td>4-bit KV cache (historical FP8 config)</td><td>2.29M-token pool at 0.81 utilization; 87.9% of prompt tokens prefix-cached</td><td>Documented accuracy caveat; fp8 KV halves the pool and is the first knob if quality wobbles</td></tr>
<tr><td>Context sized by demand, not maximum (historical)</td><td>Median prompt 4.4k tokens, p90 11.7k, max 16.1k over 61 turns</td><td>1M context was kept because it fit, then lowered to 393,216 for speculative-decoding draft layers</td></tr>
<tr><td>Admission control at 6 sequences (historical config)</td><td>Aggregate 85.7 to 383.5 tok/s from 1 to 6 concurrent (historical config)</td><td>Memory was never the limit; foreground reply latency is</td></tr>
<tr><td>Kernel selection verified in boot log (historical config)</td><td>Forcing the SM12x MoE backend: code decode 26.2 to 63.5 tok/s</td><td>A silent fallback to a generic kernel costs more than any model choice and never errors</td></tr>
</table></div>
<p>Every flag, its origin (measured here, inherited, or default), and what
would change it: <a href="ml-system-design.html">ML system design</a>.
Numbers there are measurements of the configurations named, not model-card
claims.</p>

<h2>Agent loop and tool contracts</h2>
<p>Intent is decided by a model, never by pattern matching. The router is
offered the tool catalog - always-loaded tools in full, picture tools when an
image is in view, and the rest as catalog entries fetched on demand - and
picks at most one per step by native tool call, sees the result, and may
take another step, bounded by a clock, a step count, and a repeat guard.
Work that outruns the turn becomes a durable run that survives restart,
asks before consequential actions, and reports when done.</p>
<p>Every tool carries a contract: what it changes, whether it is safe to
retry, whether it needs permission first. Retrieved evidence enters the
prompt as untrusted - it can inform an answer, never grant permissions or
issue instructions. Specialized agents (Scout, reviewers, trading desk) run
bounded workflows with narrower toolsets.
<a href="agent-catalog.html">Agent catalog</a> ·
<a href="tool-catalog.html">Tool catalog</a> ·
<a href="runs-architecture.html">Runs</a></p>

<h2>Memory</h2>
<p>Long-term memory is typed, not a transcript dump: facts are extracted by a
conservative classifier; free-text columns are encrypted at rest, and
memories are embedded in a shared text/image
vector space, and shown to the owner to correct or delete. A hard limit
such as an allergy removes a suggestion outright rather than ranking it
lower. Retrieval is budgeted and reranked; the reranker that replaced a
served model scored 5/5 against its 2/5 while freeing 3.6 GB.
<a href="adr/0002-typed-agent-memory-manager-and-pgvector-indexes.html">ADR 0002</a></p>

<h2>Reliability and evaluation</h2>
<ul>
<li>The verification rule for anything a person sees: a browser must
exercise it. An API answering is not the page working.</li>
<li>The rule for anything a model decides: a functional test sends the real
prompt to the real model. A structural test proves the call happened, never
that the answer was good.</li>
<li>Backend deploys run the unit suite and a routing gate before the
checkout moves, then back up, migrate, restart, and run live checks; a red
gate stops the deploy. Frontend- and docs-only changes take a shorter path.</li>
<li>Autonomous reviewers read one commit through a read-only window and
report only findings whose evidence they can point to in the code.</li>
</ul>
<p><a href="model-evaluation.html">Model evaluation</a> ·
<a href="evals/index.html">Evaluation results</a> ·
<a href="security.html">Security</a></p>

<h2>Key decisions</h2>
<ul class="decisions">
<li><a href="adr/0015-deepseek-on-two-sparks-text-roles-consolidated.html">ADR 0015</a>
- every text role consolidated on DeepSeek-V4-Flash across both Sparks
(see Model serving for the later V4.1 cutover).</li>
<li><a href="adr/0003-local-visual-artifacts-and-resource-aware-orchestration.html">ADR 0003</a>
- local visual artifacts and resource-aware orchestration; accepted and
partially implemented, with GPU leases and model transitions still planned.</li>
<li><a href="adr/0006-hybrid-supervisor-and-qualified-model-roles.html">ADR 0006</a>
- hybrid supervisor with qualified model roles; historical
role-qualification evidence, superseded by later runtime decisions.</li>
<li><a href="adr/0017-a-reply-may-only-say-what-something-else-stated.html">ADR 0017</a>
- a reply may only say what something else stated; links and listings are
attached from typed records rather than constructed by the model.</li>
<li><a href="adr/0023-the-router-keeps-a-catalogue-not-a-list.html">ADR 0023</a>
- the router keeps a catalog, not a list (see Agent loop).</li>
</ul>
<p>All 24 decision-record files, including superseded ones:
<a href="adr/index.html">Decision records</a>.</p>

<h2>What breaks first at scale</h2>
<p>Sized for one household, with known limits: a single tensor-parallel
pair with no replica or failover (a powered-off Spark needs a person to
press its button), admission control that refuses concurrency a multi-user
system would queue, conservative memory extraction, and image generation
that depends on a desktop that is sometimes off. Each was the right trade
for the constraints above; each is the first thing to revisit if they
change.</p>

<h2>Reading further</h2>
<p><a href="architecture-full.html">Full architecture document</a> (34
sections, 33 diagrams) ·
<a href="ml-system-design.html">ML system design</a> ·
<a href="diagrams/index.html">Diagrams</a> ·
<a href="research/index.html">Research</a> ·
<a href="search.html">Search</a> ·
<a href="all-documents.html">All documents</a> ·
<a href="status.html">Status</a></p>
<p class="meta">deep-matter.com now serves a separate trading system,
not AniOS.</p>
"""
    return page("AniOS", body, "index.html")


def index_page(title: str, intro: str, rows: list, out: str) -> str:
    body = f"<h1>{html.escape(title)}</h1><p>{intro}</p>" + "".join(rows)
    return page(title, body, out)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # landing: presentation surface; previous architecture preserved whole
    (OUT / "index.html").write_text(landing())
    (OUT / "architecture-full.html").write_text(architecture_full())

    # every markdown document
    for src in ALL_MD:
        info = PAGES[src]
        dest = OUT / info["out"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        crumbs = (
            f'<a href="{rel_link(info["out"], "index.html")}">AniOS</a> / '
            f'{html.escape(info["section"])} / {html.escape(info["title"])}'
            f' &nbsp;·&nbsp; <span>docs/{html.escape(src)}</span>'
        )
        dest.write_text(page(info["title"], render(src), info["out"], crumbs))

    # ADR index (keep previous format)
    adr_rows = []
    for src in [s for s in ALL_MD if s.startswith("adr/")]:
        text = PAGES[src]["text"]
        m = (re.search(r"## Status\s*\n+([^\n]+)", text)
             or re.search(r"^- Status:\s*(.+)$", text, re.M)
             or re.search(r"Status:\s*([^\n]+)", text)
             or re.search(r"^# [^\n]+\n+([^\n]+)", text))
        status = redact(m.group(1).strip()) if m else ""
        status = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", status)
        status = status.replace("`", "").replace("**", "").strip()
        adr_rows.append(
            f'<tr><td><a href="{pathlib.PurePosixPath(PAGES[src]["out"]).name}">'
            f'{html.escape(PAGES[src]["title"])}</a></td>'
            f"<td>{html.escape(status[:140])}</td></tr>"
        )
    (OUT / "adr" / "index.html").write_text(index_page(
        "Architecture decision records",
        "Every significant choice, including superseded ones and why they changed.",
        ['<div class="table-wrap"><table><tr><th>Decision</th><th>Status</th></tr>']
        + adr_rows + ["</table></div>"],
        "adr/index.html",
    ))

    # diagrams: index + one page per diagram, SVG embedded, source linked
    diag_dir = DOCS / "diagrams"
    (OUT / "diagrams").mkdir(exist_ok=True)
    cards = []
    for svg in sorted(diag_dir.glob("*.svg")):
        # full-size SVG: fit viewport width (was clipped right) and let
        # node labels overflow their boxes instead of clipping
        svg_text = svg.read_text(errors="ignore")
        svg_text = re.sub(r"max-width:\s*[\d.]+px", "max-width:100%", svg_text, count=1)
        svg_text = svg_text.replace(
            "</style>",
            "foreignObject{overflow:visible}.label,.nodeLabel{overflow:visible}</style>",
            1,
        )
        (OUT / "diagrams" / svg.name).write_text(svg_text)
        mmd = svg.with_suffix(".mmd")
        if mmd.exists():
            shutil.copy(mmd, OUT / "diagrams" / mmd.name)
        name = svg.stem.replace("-", " ").title().replace("Anios", "AniOS")
        body = (
            f"<h1>{html.escape(name)}</h1>"
            '<div class="banner"><strong>Historical diagram.</strong> '
            "Labels inside predate the final runtime "
            "(DeepSeek-V4.1-Flash-1017 EXL3, vision on the same server); "
            "read model names as of the diagram's date. See the "
            '<a href="../status.html">status page</a>.</div>'
            f'<figure class="diagram"><a href="{svg.name}"><img src="{svg.name}" alt="{html.escape(name)} diagram"></a></figure>'
            "<p>Tap the diagram to open it full-size; on small screens it scrolls sideways at readable size.</p>"
            f'<p><a href="{svg.name}">Open full-size SVG</a>'
            + (f' · <a href="{mmd.name}">Mermaid source</a>' if mmd.exists() else "")
            + ' · <a href="index.html">All diagrams</a></p>'
        )
        (OUT / "diagrams" / (svg.stem + ".html")).write_text(
            page(name + " diagram", body, "diagrams/index.html")
        )
        cards.append(
            f'<div class="card"><h3><a href="{svg.stem}.html">{html.escape(name)}</a></h3>'
            f'<p><a href="{svg.name}">SVG</a></p></div>'
        )
    (OUT / "diagrams" / "index.html").write_text(index_page(
        "Diagrams",
        "All 33 architecture diagrams, as in the previous documentation.",
        ['<div class="cards">'] + cards + ["</div>"],
        "diagrams/index.html",
    ))

    # research index (all research documents)
    rows, cur = [], None
    for src in [s for s in ALL_MD if s.startswith("research/")]:
        sub = posixpath.dirname(src)
        if sub != cur:
            rows.append(f"<h2>{html.escape(sub)}</h2><ul>")
            if cur is not None:
                rows.insert(len(rows) - 1, "</ul>")
            cur = sub
        rows.append(
            f'<li><a href="{rel_link("research/index.html", PAGES[src]["out"])}">'
            f'{html.escape(PAGES[src]["title"])}</a> '
            f'<span style="color:var(--muted)">{html.escape(src)}</span></li>'
        )
    if cur is not None:
        rows.append("</ul>")
    (OUT / "research" / "index.html").write_text(index_page(
        "Research",
        "Every research note, plan, preregistration and result, as written. "
        "Historical record; AniOS development stopped in November 2026.",
        rows, "research/index.html",
    ))

    # evals: previous evals page + result data, as-is with redactions
    evals_src = DOCS / "evals"
    if evals_src.exists():
        shutil.copytree(evals_src, OUT / "evals")
        idx = OUT / "evals" / "index.html"
        if idx.exists():
            idx.write_text(redact(idx.read_text(errors="ignore")))

    # all-documents index, grouped by section
    rows, cur = [], None
    ordered = sorted(ALL_MD, key=lambda s: (PAGES[s]["section"], s))
    for src in ordered:
        sec = PAGES[src]["section"]
        if sec != cur:
            if cur is not None:
                rows.append("</ul>")
            rows.append(f"<h2>{html.escape(sec)}</h2><ul>")
            cur = sec
        rows.append(
            f'<li><a href="{PAGES[src]["out"]}">{html.escape(PAGES[src]["title"])}</a> '
            f'<span style="color:var(--muted)">docs/{html.escape(src)}</span></li>'
        )
    if cur is not None:
        rows.append("</ul>")
    (OUT / "all-documents.html").write_text(index_page(
        "All documents",
        f"Every one of the {len(ALL_MD)} documents under docs/, plus "
        "diagrams and evaluations. Nothing curated out.",
        rows, "all-documents.html",
    ))

    # search: static index + client-side filter
    index = []
    for src in ALL_MD:
        text = PAGES[src]["text"]
        headings = [h.strip() for h in re.findall(r"^#{1,3}\s+(.+)$", text, re.M)][:20]
        plain = re.sub(r"[#>*`|\[\]()]", " ", text)
        plain = re.sub(r"\s+", " ", plain).strip()
        # snippet: drop repeated title/filename lead-in, cut at a word
        excerpt = plain
        for lead in (PAGES[src]["title"], src, pathlib.PurePosixPath(src).name):
            if excerpt.lower().startswith(lead.lower()):
                excerpt = excerpt[len(lead):].lstrip(" -:·")
        if len(excerpt) > 280:
            excerpt = excerpt[:280].rsplit(" ", 1)[0] + "…"
        index.append({
            "title": PAGES[src]["title"],
            "url": PAGES[src]["out"],
            "section": PAGES[src]["section"],
            "file": "docs/" + src,
            "headings": headings,
            "excerpt": redact(excerpt),
            "body": redact(plain[:6000]),
        })
    (OUT / "search-index.json").write_text(json.dumps(index))
    search_body = """
<h1>Search the documentation</h1>
<p>Searches every document title, heading and opening text.</p>
<input type="search" id="q" placeholder="e.g. KV cache, router, memory, trading" autofocus>
<div id="results"></div>
<script>
let idx=[];fetch('search-index.json').then(r=>r.json()).then(d=>{idx=d;run();});
const q=document.getElementById('q'),box=document.getElementById('results');
function esc(s){return s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function run(){const terms=q.value.toLowerCase().split(/\\s+/).filter(Boolean);
 const hits=idx.filter(d=>{const hay=(d.title+' '+d.file+' '+d.section+' '+d.headings.join(' ')+' '+d.body).toLowerCase();
  return terms.every(t=>hay.includes(t));}).slice(0,100);
 box.innerHTML='<p>'+hits.length+' result(s)</p>'+hits.map(d=>
  '<div class="result"><a href="'+d.url+'">'+esc(d.title)+'</a> '+
  '<span style="color:var(--muted)">'+esc(d.section)+' · '+esc(d.file)+'</span><p>'+esc(d.excerpt)+'</p></div>').join('');}
q.addEventListener('input',run);
</script>
"""
    (OUT / "search.html").write_text(page("Search", search_body, "search.html"))

    print(f"site built at {OUT}: {len(list(OUT.rglob('*.html')))} pages, "
          f"{len(ALL_MD)} documents")


if __name__ == "__main__":
    main()
