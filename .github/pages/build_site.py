#!/usr/bin/env python3
"""Build the AniOS documentation site.

The site has two layers. The walkthrough (docs/walkthrough/NN-*.md) presents
the architecture in thirteen pages for a peer engineer: overview, then one
chapter per topic. The reference layer publishes every other document under
docs/ with an index per kind (design documents, decision records, diagrams,
research, evaluations), and keeps the previous self-contained architecture
atlas whole as architecture-full.html.

Credentials, internal addresses, and personal identifiers are redacted in
everything rendered, including the search index. Historical records carry a
banner rather than being hidden.

Usage: python3 .github/pages/build_site.py [output_dir]   (default _site)
Requires: markdown (pip install markdown)
"""
import hashlib
import html
import json
import pathlib
import posixpath
import re
import shutil
import sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
DOCS = ROOT / "docs"
WALK = DOCS / "walkthrough"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
REPO = "https://github.com/MallyaAni/PersonalAssistant"
BRANCH = "docs/anios-staleness-fix-2026-12-14"
REPO_BLOB = f"{REPO}/blob/{BRANCH}/"
REPO_TREE = f"{REPO}/tree/{BRANCH}/"
SITE_BASE = "/PersonalAssistant/"

# Reference documents, in reading order: (source, label, group).
CORE = [
    ("STATUS.md", "Status", "Start here"),
    ("ARCHITECTURE.md", "Architecture", "Architecture"),
    ("SECURITY.md", "Security", "Architecture"),
    ("RUNTIME_CAPABILITIES.md", "Runtime capabilities", "Architecture"),
    ("DGX_MIGRATION.md", "DGX migration", "Architecture"),
    ("ML_SYSTEM_DESIGN.md", "ML system design", "Models and serving"),
    ("MODEL_EVALUATION.md", "Model evaluation", "Models and serving"),
    ("AGENT_PLATFORM_PLAN.md", "Agent platform plan", "Agents and tools"),
    ("AGENT_CATALOG.md", "Agent catalog", "Agents and tools"),
    ("TOOL_CATALOG.md", "Tool catalog", "Agents and tools"),
    ("RUNS_ARCHITECTURE.md", "Durable runs", "Agents and tools"),
    ("TASKS_ARCHITECTURE.md", "Tasks and skills", "Agents and tools"),
    ("ROUTER_ARCHITECTURE_OPTIONS.md", "Router options", "Agents and tools"),
    ("EVENTS_ARCHITECTURE.md", "Events", "Product surfaces"),
    ("CHECKIN_ARCHITECTURE.md", "Check-ins", "Product surfaces"),
    ("GROUP_CHATS_ARCHITECTURE.md", "Group chats", "Product surfaces"),
    ("DOCUMENT_KNOWLEDGE_ARCHITECTURE.md", "Document knowledge", "Product surfaces"),
    ("BROWSER_ARCHITECTURE.md", "Browser", "Product surfaces"),
    ("DEVELOPMENT_GUIDE.md", "Development guide", "Operations"),
    ("RESTORE.md", "Restore", "Operations"),
    ("diagrams/README.md", "Diagram catalog", "Operations"),
    ("ROADMAP.md", "Roadmap (frozen)", "History"),
    ("CHANGELOG.md", "Changelog (frozen)", "History"),
    ("NEXT_SESSION.md", "Session log (frozen)", "History"),
    ("TRADING_ROADMAP.md", "Trading roadmap", "Market research (separate system)"),
    ("MARKET_SLICE_1_REVIEW.md", "Market slice review", "Market research (separate system)"),
]
CORE_LABEL = {src: label for src, label, _ in CORE}
CORE_GROUP = {src: group for src, _, group in CORE}
GROUP_NOTES = {
    "Start here": "What is current, what is history, and where the code lives.",
    "Architecture": "The system as built: components, trust boundaries, and deployment.",
    "Models and serving": "Which models run, how they are served, and the measurements behind every flag.",
    "Agents and tools": "The agent loop, tool contracts, durable runs, and the specialised agents.",
    "Product surfaces": "Designs for the capabilities people use directly.",
    "Operations": "How the system is built, deployed, verified, and restored.",
    "History": "Records kept as written at the time.",
    "Market research (separate system)": "Built afterwards in the same repository. Not part of AniOS.",
}
# Documents that are records of their time: a banner on the rendered page.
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
    # internal addresses
    (re.compile(r"[\w.+-]+@172\.16\.8\.\d+"), "user@spark-lan"),
    (re.compile(r"172\.16\.8\.\d+"), "spark-lan"),
    (re.compile(r"192\.168\.\d+\.\d+"), "lan-host"),
    # personal mailboxes and home directories
    (re.compile(r"[\w.+-]+@gmail\.com"), "an email address"),
    (re.compile(r"[\w.+-]+@agentmail\.to"), "the system mailbox"),
    (re.compile(r"/(home|Users)/[^/\s\"'<>`)\]]+"), r"/\1/user"),
    (re.compile(r"\b([A-Za-z]:\\Users\\)[^\\\n<>\"`]+"), r"\1user"),
]
# Account and host names kept out of the published site, stored as SHA-256
# digests of the lower-cased name so this public file does not list them.
# Each maps to a neutral label. To add one:
#   python3 -c "import hashlib; print(hashlib.sha256(b'name').hexdigest())"
REDACTED_NAMES = {
    "b319662c3e541960a1d65c9ccdc3856bf8bc8ea7749cf1b6dbee289ddacba71e": "user",
    "e1e0741f81f739b8d926dc8f2554282ee8458c4de7df706848396d83ebd23f38": "user",
    "29784a95d7e9a37980de259af6ec7a355ec50cb77a328add1d7e53a33f5ea5c7": "owner",
    "0195e6f1b316f4d487ffc0146e3c69aa13994a0235ef1383c3747b96c5427ad4": "spark1",
    "f3ddda866eafd6ae8cb67ae4558f7cae651e575dc78970345b1d9baf452065d8": "spark2",
    "d04c4a288e698aed1687446500862e2fe4956553b346c329342446cfa993e4e8": "member-1",
    "c34c4236093d7f04c0eb90307c85edad4e7559dc76b5ea3361c15b1cd48106a9": "member-1",
    "961f885e4b29724eb22b89b4cb6fff039754dc2d9ad42c17135ec3a4785c7081": "member-2",
    "1d4cd88393453e48e5b9c1a3cd7871f59e06f0f859b8b80350f31223e65d10e8": "member-3",
    "179ab2a5bf4bec94a8e4a97af538bdb891c8e301ed9c4f995aaafc2d45d9b898": "member-4",
}
NAME_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]")

# Gallery groups for the diagram index, in reading order.
DIAGRAM_GROUPS = [
    ("System", "The whole system and how it is deployed.",
     ["anios-system", "runtime-deployment", "authentication-subsystem", "frontend-subsystem"]),
    ("Agentic design", "How a turn becomes a bounded loop of model decisions, tools, and memory.",
     ["chat-orchestration", "context-management", "memory-overview", "memory-subsystem",
      "tool-memory-subsystem", "agent-runs-subsystem", "scheduled-tasks-subsystem"]),
    ("Agents", "One view per agent: what the model decides, and what is decided for it.",
     ["agent-scout", "agent-deck", "agent-diagram", "agent-memory", "agent-review",
      "agent-security", "agent-experience"]),
    ("Subsystems", "Channels, retrieval, documents, and artifacts.",
     ["search-research-subsystem", "document-knowledge", "discovery-subsystem", "imessage-bridge",
      "group-chats-subsystem", "visual-artifact-subsystem", "presentation-subsystem",
      "architecture-maintenance-subsystem"]),
    ("Serving and scale", "Model serving as measured, and the designs beyond it.",
     ["inference-scaling-target", "ml-serving-design", "visual-memory-editing-target"]),
    ("Market research (separate system)", "Built afterwards in the same repository. Not part of AniOS.",
     ["market-data", "session-price-collection", "agent-trading", "agent-trading-desk"]),
]
DIAGRAM_BADGES = {
    "inference-scaling-target": ("Target design", "target"),
    "visual-memory-editing-target": ("Partly a target", "target"),
    "ml-serving-design": ("Historical: FP8 configuration", "historical"),
    "market-data": ("Separate system", "separate"),
    "session-price-collection": ("Separate system", "separate"),
    "agent-trading": ("Separate system", "separate"),
    "agent-trading-desk": ("Separate system", "separate"),
}

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='8' fill='%231b6d88'/%3E%3Ctext x='16' y='22.5' "
           "font-family='Arial,sans-serif' font-size='18' font-weight='700' fill='white' "
           "text-anchor='middle'%3EA%3C/text%3E%3C/svg%3E")


# ---------------------------------------------------------------- helpers
# Removes credentials, internal addresses, and personal identifiers from text.
def redact(text: str) -> str:
    for pat, repl in REDACTIONS:
        text = pat.sub(repl, text)
    return NAME_TOKEN.sub(_name_label, text)


# Returns the digest a name is listed under in REDACTED_NAMES.
def _digest(name: str) -> str:
    return hashlib.sha256(name.lower().encode()).hexdigest()


# Replaces a listed name, whole or as one part of a dotted host name, with its label.
def _name_label(m) -> str:
    token = m.group(0)
    if len(token) > 40:
        return token
    label = REDACTED_NAMES.get(_digest(token))
    if label:
        return label
    if "." in token:
        return ".".join(REDACTED_NAMES.get(_digest(part), part) for part in token.split("."))
    return token


# Escapes text for an HTML attribute or element body.
def esc(s: str) -> str:
    return html.escape(s, quote=True)


# Turns a heading or label into a URL-safe fragment.
def slugify(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s.lower())
    return re.sub(r"[\s_]+", "-", s).strip("-")


# Returns the relative path from one output page to another.
def rel_link(from_out: str, to_out: str) -> str:
    return posixpath.relpath(to_out, posixpath.dirname(from_out) or ".")


# Returns the prefix that leads from an output page back to the site root.
def root_prefix(out: str) -> str:
    return "../" * out.count("/")


# Splits YAML-style front matter from a walkthrough chapter.
def front_matter(text: str):
    if not text.startswith("---\n"):
        return {}, text
    end = text.index("\n---", 4)
    meta = {}
    for line in text[4:end].splitlines():
        key, _, value = line.partition(":")
        if key.strip():
            meta[key.strip()] = value.strip()
    return meta, text[end + 4:].lstrip("\n")


# Finds a document's title: its first level-one heading, else its file name.
def title_of(text: str, src_rel: str) -> str:
    for line in text.splitlines()[:40]:
        if line.startswith("# "):
            return line[2:].strip().strip("*`")[:120]
    return pathlib.PurePosixPath(src_rel).stem.replace("_", " ").replace("-", " ").title()


# Picks the first substantial prose paragraph of a document as a one-line description.
def blurb(text: str, limit: int = 180) -> str:
    for para in re.split(r"\n\s*\n", text):
        p = para.strip()
        if not p or p.startswith(("#", ">", "|", "```", "<", "- ", "* ", "---", "**Status", "Status:", "Date:")):
            continue
        if re.match(r"^\d+\.\s", p):
            continue
        p = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", p)
        p = re.sub(r"[*_`]", "", p)
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) < 50:
            continue
        if len(p) > limit:
            p = p[:limit].rsplit(" ", 1)[0].rstrip(",;:(") + "\u2026"
        return redact(p)
    return ""


# Reduces rendered HTML to plain text for the search index.
def plain_text(fragment: str) -> str:
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------- inventory
# Maps a docs-relative markdown path to its page under reference/.
def _reference_out(src: str) -> str:
    if src == "diagrams/README.md":
        return "reference/diagram-catalog.html"
    p = pathlib.PurePosixPath(src)
    if len(p.parts) == 1:
        return "reference/" + p.stem.lower().replace("_", "-") + ".html"
    return "reference/" + str(p.with_suffix(".html"))


# Classifies a reference document into its library group.
def _group_of(src: str) -> str:
    if src in CORE_GROUP:
        return CORE_GROUP[src]
    top = src.split("/")[0]
    return {
        "adr": "Decision records",
        "trading": "Market research (separate system)",
        "research": "Research",
    }.get(top, "Documents")


CHAPTERS = []
for path in sorted(WALK.glob("[0-9][0-9]-*.md")):
    meta, body = front_matter(path.read_text())
    number = int(path.name[:2])
    CHAPTERS.append({
        "n": number,
        "src": f"walkthrough/{path.name}",
        "out": "index.html" if number == 0 else path.stem[3:] + ".html",
        "title": meta.get("title", path.stem),
        "nav": meta.get("nav", meta.get("title", path.stem)),
        "eyebrow": meta.get("eyebrow", ""),
        "summary": meta.get("summary", ""),
        "body": body,
    })
CHAPTER_OUT = {c["src"]: c["out"] for c in CHAPTERS}

ALL_MD = sorted(
    str(p.relative_to(DOCS)).replace("\\", "/") for p in DOCS.rglob("*.md")
    if not str(p.relative_to(DOCS)).replace("\\", "/").startswith("walkthrough/")
)
REF = {}
for src in ALL_MD:
    text = (DOCS / src).read_text(errors="ignore")
    REF[src] = {
        "out": _reference_out(src),
        "title": CORE_LABEL.get(src) or title_of(text, src),
        "group": _group_of(src),
        "text": text,
    }
_seen = {}
for src, info in REF.items():
    if info["title"] in _seen and _seen[info["title"]] != src:
        info["title"] = f"{info['title']} ({info['group']})"
    _seen[info["title"]] = src
ADRS = [s for s in ALL_MD if s.startswith("adr/")]
# One record per ADR number. A "-detail" file is that number's record only when
# no other file carries the number; otherwise it is a supporting brief.
ADR_RECORDS, ADR_BRIEFS = [], []
for _src in ADRS:
    _primary = any(s[4:8] == _src[4:8] and not s.endswith("-detail.md") for s in ADRS)
    (ADR_BRIEFS if _src.endswith("-detail.md") and _primary else ADR_RECORDS).append(_src)
# The day each record was first committed (git log --diff-filter=A). Kept here
# because the Pages build checks out one commit, without the history.
ADR_WRITTEN = {
    "0001": "2026-07-15", "0002": "2026-07-18", "0003": "2026-07-18", "0004": "2026-07-23",
    "0005": "2026-07-25", "0006": "2026-07-26", "0007": "2026-07-27", "0008": "2026-07-31",
    "0009": "2026-07-31", "0010": "2026-08-02", "0011": "2026-08-02", "0012": "2026-08-23",
    "0013": "2026-08-23", "0014": "2026-08-23", "0015": "2026-08-24", "0016": "2026-08-28",
    "0017": "2026-08-29", "0018": "2026-08-29", "0019": "2026-08-30", "0020": "2026-09-02",
    "0021": "2026-09-02", "0022": "2026-09-02", "0023": "2026-09-03",
}
RESEARCH = [s for s in ALL_MD if s.startswith("research/")]
TRADING = [s for s in ALL_MD if s.startswith("trading/")]


# Reads the diagram catalog table: title and the question each view answers.
def _diagram_catalog() -> dict:
    catalog, agent_rows = {}, False
    for line in (DOCS / "diagrams" / "README.md").read_text().splitlines():
        if line.startswith("## "):
            agent_rows = "agent" in line.lower()
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        m = re.search(r"\(([\w-]+)\.mmd\)", line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        title = re.sub(r"[*`]", "", cells[0])
        question = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cells[1])
        question = re.sub(r"[*`]", "", question)
        if agent_rows:
            if "agent" not in title.lower():
                title += " agent"
            if not question.endswith("?"):
                question = "What the model decides: " + question[0].lower() + question[1:]
        catalog[m.group(1)] = {"title": title, "question": question}
    return catalog


DIAGRAM_INFO = _diagram_catalog()
DIAGRAM_SLUGS = sorted(p.stem for p in (DOCS / "diagrams").glob("*.svg"))
_ordered = [s for _, _, slugs in DIAGRAM_GROUPS for s in slugs if s in DIAGRAM_SLUGS]
DIAGRAM_ORDER = _ordered + [s for s in DIAGRAM_SLUGS if s not in _ordered]
DIAGRAM_GROUP_OF = {s: g for g, _, slugs in DIAGRAM_GROUPS for s in slugs}
SVG_SIZE = {}


# Gives a diagram its display title.
def diagram_title(slug: str) -> str:
    if slug in DIAGRAM_INFO:
        return DIAGRAM_INFO[slug]["title"]
    return slug.replace("-", " ").capitalize().replace("Anios", "AniOS")


# ---------------------------------------------------------------- links
# Maps a docs-relative path to its published location, or to the repository for code.
def site_target(resolved: str) -> str:
    r = resolved.rstrip("/") or "."
    if r in CHAPTER_OUT:
        return CHAPTER_OUT[r]
    if r in REF:
        return REF[r]["out"]
    directories = {
        "adr": "reference/adr/index.html",
        "diagrams": "diagrams/index.html",
        "research": "reference/research/index.html",
        "evals": "evals/index.html",
        "walkthrough": "index.html",
        ".": "reference/index.html",
    }
    if r in directories:
        return directories[r]
    if r == "architecture.html":
        return "architecture-full.html"
    if r.startswith("diagrams/") and r.endswith((".svg", ".mmd")):
        return r
    if r.startswith("evals/"):
        return r
    if r.startswith("../"):
        target = r[3:]
        return (REPO_TREE if (ROOT / target).is_dir() else REPO_BLOB) + target
    if (DOCS / r).is_dir():
        return REPO_TREE + "docs/" + r
    return REPO_BLOB + "docs/" + r


LINK_ATTR = re.compile(r'(<(?:a|img)\b[^>]*?\s(?:href|src)=")([^"]*)(")')


# Rewrites every relative href/src in rendered HTML to the published page it points at.
def rewrite_links(body: str, src_rel: str, from_out: str) -> str:
    src_dir = posixpath.dirname(src_rel)

    def sub(m):
        target = html.unescape(m.group(2)).strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "#", "data:", "//", "javascript:")):
            return m.group(0)
        path, sep, anchor = target.partition("#")
        if not path:
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(src_dir, path))
        new = site_target(resolved)
        if not new.startswith("http"):
            new = rel_link(from_out, new)
        return m.group(1) + esc(new + (sep + anchor if sep else "")) + m.group(3)

    return LINK_ATTR.sub(sub, body)


# ---------------------------------------------------------------- rendering
MD_EXTENSIONS = ["tables", "fenced_code", "toc", "sane_lists", "md_in_html"]


# Makes heading ids the way GitHub does, so anchors written against GitHub keep working.
def github_slug(value: str, separator: str = "-") -> str:
    value = re.sub(r"[^\w\- ]", "", value.strip().lower())
    return value.replace(" ", separator)


# Converts markdown to HTML with the extensions every page uses.
def md_to_html(text: str) -> str:
    return markdown.markdown(text, extensions=MD_EXTENSIONS,
                             extension_configs={"toc": {"slugify": github_slug}})


FIG_RE = re.compile(r"<p>\s*(<img\b[^>]*>)\s*</p>")


# Builds the figure card for a diagram: header with actions, the image, and a caption.
def figure_html(slug: str, src: str, detail: str, title: str, caption: str, hero: bool = False) -> str:
    w, h = SVG_SIZE.get(slug, (None, None))
    size = f' width="{w}" height="{h}"' if w else ""
    cap = f"<figcaption>{caption}</figcaption>" if caption else ""
    detail_link = f'<a class="btn" href="{esc(detail)}">Details</a>' if detail else ""
    return (
        f'<figure class="fig{" hero" if hero else ""}" data-viewer data-src="{esc(src)}" data-title="{esc(title)}">'
        f'<div class="fig-head"><span class="fig-title">{esc(title)}</span><span class="fig-actions">'
        f'<a class="btn primary" href="{esc(src)}" data-open>Expand</a>{detail_link}</span></div>'
        f'<a class="fig-body" href="{esc(src)}" data-open aria-label="Open {esc(title)} in the diagram viewer">'
        f'<img src="{esc(src)}" alt="{esc(title)}"{size} loading="lazy" decoding="async"></a>{cap}</figure>'
    )


# Turns each standalone diagram image into a figure card with the full-screen viewer.
def figures(body: str, page_out: str, first_is_hero: bool = False) -> str:
    state = {"first": first_is_hero}

    def sub(m):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1)))
        src = attrs.get("src", "")
        on_site = posixpath.normpath(posixpath.join(posixpath.dirname(page_out), src))
        if not src.endswith(".svg") or not on_site.startswith("diagrams/"):
            return m.group(0)
        slug = posixpath.basename(src)[:-4]
        title = html.unescape(attrs.get("alt", "")) or diagram_title(slug)
        detail = rel_link(page_out, f"diagrams/{slug}.html") if slug in SVG_SIZE else ""
        hero, state["first"] = state["first"], False
        return figure_html(slug, src, detail, title, attrs.get("title", ""), hero)

    return FIG_RE.sub(sub, body)


LABELS = "Decision|Alternatives|Rationale|Why|Cost|Revisit if|Outcome|What happened|Lesson|Now"


# Marks the labelled paragraphs of decision and lesson cards for styling.
def label_paragraphs(body: str) -> str:
    return re.sub(
        rf"<p><strong>({LABELS})\.</strong>",
        lambda m: f'<p class="lbl lbl-{slugify(m.group(1))}"><strong>{m.group(1)}.</strong>',
        body,
    )


HEAD_RE = re.compile(r'<h([23]) id="([^"]+)">(.*?)</h\1>', re.S)


# Lists the headings of a rendered page for its "On this page" panel.
def toc_entries(body: str, levels=(2, 3)) -> list:
    entries = []
    for level, hid, inner in HEAD_RE.findall(body):
        if int(level) in levels:
            entries.append((int(level), hid, html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()))
    return entries


# Wraps tables so wide ones scroll inside their own box.
def wrap_tables(body: str) -> str:
    return body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")


# Builds the chapter cards shown on the overview.
def chapter_cards(from_out: str) -> str:
    cards = []
    for ch in CHAPTERS[1:]:
        cards.append(
            f'<a class="chapter-card" href="{rel_link(from_out, ch["out"])}">'
            f'<span class="num">{ch["n"]:02d}</span><span class="topic">{esc(ch["eyebrow"])}</span>'
            f'<strong>{esc(ch["title"])}</strong><span class="sum">{esc(ch["summary"])}</span></a>'
        )
    return '<div class="chapter-grid">' + "".join(cards) + "</div>"


# Renders one walkthrough chapter's body.
def render_chapter(ch: dict) -> str:
    text = redact(ch["body"])
    text = re.sub(r"<!-- chapters:start -->.*?<!-- chapters:end -->", "\n<div data-chapters></div>\n", text, flags=re.S)
    body = md_to_html(text)
    body = wrap_tables(body)
    body = rewrite_links(body, ch["src"], ch["out"])
    body = figures(body, ch["out"], first_is_hero=ch["n"] == 0)
    body = label_paragraphs(body)
    return body.replace("<div data-chapters></div>", chapter_cards(ch["out"]))


# Renders one reference document's body, with a banner on a historical record that does not already say so.
def render_reference(src: str) -> str:
    info = REF[src]
    text = redact(info["text"])
    # a wrapped "(vLLM\n#50925)" is an issue reference, not a heading
    text = re.sub(r"(\S)\n#(\d+\))", r"\1 #\2", text)
    text = re.sub(r"^#(\d)", r"\\#\1", text, flags=re.M)
    body = md_to_html(text)
    body = wrap_tables(body)
    body = re.sub(r"(</(?:code|a|strong|em)>)\s+([.,;:!?])", r"\1\2", body)
    body = rewrite_links(body, src, info["out"])
    body = figures(body, info["out"])
    banner = ""
    says_so = "historical record" in info["text"][:800].lower()
    if (src in HISTORICAL or src.startswith(("research/", "trading/"))) and not says_so:
        banner = (
            '<div class="banner"><strong>Historical record.</strong> Kept as written at the time. '
            "AniOS development stopped in November 2026; the "
            f'<a href="{rel_link(info["out"], REF["STATUS.md"]["out"])}">status page</a> says what is current.</div>'
        )
    return banner + body


# ---------------------------------------------------------------- page shell
# Builds the left navigation: the walkthrough, then the diagrams, then the reference library.
def sidebar(out: str, kind: str) -> str:
    def link(target, label, num=None):
        on = ' class="on" aria-current="page"' if target == out else ""
        n = f'<span class="n">{num}</span>' if num is not None else ""
        return f'<a{on} href="{esc(rel_link(out, target))}">{n}<span>{esc(label)}</span></a>'

    parts = ["<h2>Walkthrough</h2>"]
    for ch in CHAPTERS:
        parts.append(link(ch["out"], ch["nav"], f'{ch["n"]:02d}' if ch["n"] else "\u2022"))
    parts.append("<h2>Diagrams</h2>")
    parts.append(link("diagrams/index.html", "All diagrams"))
    for group, _, slugs in DIAGRAM_GROUPS:
        present = [s for s in slugs if s in DIAGRAM_SLUGS]
        separate = group.startswith("Market research")
        if not present or (separate and kind != "diagram"):
            continue
        if kind == "diagram":
            parts.append(f'<h3>{esc(group)}</h3><div class="sub">')
            parts.extend(link(f"diagrams/{s}.html", diagram_title(s)) for s in present)
            parts.append("</div>")
        else:
            parts.append(link(f"diagrams/index.html#{slugify(group)}", group))
    parts.append(link("architecture-full.html", "Architecture atlas"))
    parts.append("<h2>Reference</h2>")
    for target, label in [
        ("reference/index.html", "Reference library"),
        ("reference/adr/index.html", "Decision records"),
        ("reference/research/index.html", "Research"),
        ("evals/index.html", "Model evaluations"),
        ("reference/all-documents.html", "All documents"),
        ("search.html", "Search"),
    ]:
        parts.append(link(target, label))
    if kind == "adr":
        parts.append('<h2>Decision records</h2><div class="sub">')
        parts.extend(link(REF[s]["out"], REF[s]["title"]) for s in ADRS)
        parts.append("</div>")
    elif kind == "ref":
        group = None
        for src, label, grp in CORE:
            if grp != group:
                if group is not None:
                    parts.append("</div>")
                parts.append(f'<h2>{esc(grp)}</h2><div class="sub">')
                group = grp
            parts.append(link(REF[src]["out"], label))
        parts.append("</div>")
    elif kind == "research":
        here = posixpath.dirname(out)
        siblings = [s for s in RESEARCH + TRADING if posixpath.dirname(REF[s]["out"]) == here]
        if 1 < len(siblings) <= 40:
            parts.append('<h2>In this folder</h2><div class="sub">')
            parts.extend(link(REF[s]["out"], REF[s]["title"]) for s in siblings)
            parts.append("</div>")
    return "\n".join(parts)


# Builds the "On this page" panel.
def toc_panel(entries: list) -> str:
    if len(entries) < 2:
        return ""
    links = "".join(
        f'<a class="l{lvl}" href="#{esc(hid)}">{esc(text)}</a>' for lvl, hid, text in entries
    )
    return f'<h2>On this page</h2><nav aria-label="On this page">{links}</nav>'


# Wraps a page body in the shared header, navigation, and scripts.
def page(*, out: str, title: str, body: str, kind: str, description: str = "",
         toc: list = None, prev: dict = None, nxt: dict = None, base: str = "") -> str:
    root = root_prefix(out)
    full_title = title if title.startswith("AniOS") else f"{title} \u00b7 AniOS"
    head_links = ""
    if prev:
        head_links += f'<link rel="prev" href="{esc(rel_link(out, prev["out"]))}">'
    if nxt:
        head_links += f'<link rel="next" href="{esc(rel_link(out, nxt["out"]))}">'
    tops = [
        ("diagrams/index.html", "Diagrams", kind in ("diagram", "gallery")),
        ("reference/adr/index.html", "Decisions", kind == "adr"),
        ("reference/index.html", "Reference", kind in ("ref", "research", "library")),
    ]
    top_links = "".join(
        '<a{} href="{}{}">{}</a>'.format(' class="on"' if on else "", root, target, label)
        for target, label, on in tops
    )
    toc_html = toc_panel(toc or [])
    desc = esc(description or "AniOS: a self-hosted, multi-channel agentic assistant on two DGX Sparks.")
    base_tag = f'<base href="{base}">' if base else ""
    return f"""<!DOCTYPE html>
<html lang="en" data-root="{root}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{base_tag}<title>{esc(full_title)}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{esc(full_title)}"><meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="{root}assets/site.css">{head_links}\n<script>try{{if(localStorage.getItem("anios-present")==="1")document.documentElement.classList.add("present")}}catch(e){{}}</script>
</head><body class="k-{kind}">
<a class="skip" href="#content">Skip to content</a>
<header class="top">
<button class="menu-btn" type="button" aria-label="Open navigation" aria-controls="sidebar" aria-expanded="false">&#9776;</button>
<a class="brand" href="{root}index.html"><span class="logo">A</span>AniOS<span class="brand-sub">Architecture walkthrough</span></a>
<div class="search" role="search"><input id="q" type="search" placeholder="Search the docs" aria-label="Search the documentation" autocomplete="off" spellcheck="false"><kbd>/</kbd><div class="search-pop" id="search-pop" hidden></div></div>
<button class="present-btn" type="button" aria-pressed="false" title="Presentation mode: hides the side panels and enlarges the page (P)">Present</button>\n<nav class="top-links" aria-label="Sections">{top_links}</nav>
</header>
<div class="scrim"></div>
<div class="shell">
<aside class="sidebar" id="sidebar" aria-label="Documentation">{sidebar(out, kind)}</aside>
<main class="content" id="content">{body}</main>
<aside class="toc">{toc_html}</aside>
</div>
<script src="{root}assets/site.js" defer></script>
</body></html>
"""


# Builds the previous/next links at the foot of a chapter.
def pager(out: str, prev: dict, nxt: dict) -> str:
    cells = []
    if prev:
        label = "Overview" if prev["n"] == 0 else f'{prev["n"]}. {prev["title"]}'
        cells.append(f'<a class="prev" href="{esc(rel_link(out, prev["out"]))}"><span>\u2190 Previous</span><strong>{esc(label)}</strong></a>')
    if nxt:
        label = f'{nxt["n"]}. {nxt["title"]}'
        cells.append(f'<a class="next" href="{esc(rel_link(out, nxt["out"]))}"><span>Next \u2192</span><strong>{esc(label)}</strong></a>')
    hint = ('<p class="keyhint"><kbd>\u2190</kbd> <kbd>\u2192</kbd> move between chapters \u00b7 <kbd>P</kbd> presentation mode \u00b7 <kbd>/</kbd> search</p>')
    return f'<nav class="pager" aria-label="Chapters">{"".join(cells)}</nav>{hint}'


# ---------------------------------------------------------------- diagrams
# Gives a diagram SVG an intrinsic size and unclipped labels, and redacts it.
def normalize_svg(text: str):
    text = redact(text)
    m = re.search(r"<svg\b[^>]*>", text)
    if not m:
        return text, (1200, 800)
    tag = m.group(0)
    box = re.search(r'viewBox="([^"]+)"', tag)
    w, h = 1200.0, 800.0
    if box:
        nums = [float(x) for x in box.group(1).replace(",", " ").split()]
        if len(nums) == 4:
            w, h = nums[2], nums[3]
    new = re.sub(r'\s(?:width|height)="[^"]*"', "", tag)
    new = new.replace("<svg", f'<svg width="{w:.0f}" height="{h:.0f}"', 1)
    new = re.sub(r"max-width:\s*[\d.]+px;?\s*", "", new)
    text = text.replace(tag, new, 1)
    text = text.replace("</style>", "foreignObject{overflow:visible}.label,.nodeLabel{overflow:visible}</style>", 1)
    return text, (round(w), round(h))


# Pulls node and edge labels out of a Mermaid source so diagrams are searchable by their contents.
def _mermaid_labels(mmd: pathlib.Path) -> str:
    if not mmd.exists():
        return ""
    text = redact(mmd.read_text(errors="ignore"))
    labels = re.findall(r'[\[\(\{]+"?([^\]\)\}"]{3,})"?[\]\)\}]+', text) + re.findall(r"\|([^|]{3,})\|", text)
    return re.sub(r"\s+", " ", " ".join(lbl.replace("<br/>", " ") for lbl in labels))[:3000]


# Copies every diagram, then writes the gallery and one page per diagram.
def build_diagrams() -> list:
    src_dir, out_dir = DOCS / "diagrams", OUT / "diagrams"
    out_dir.mkdir(parents=True, exist_ok=True)
    for slug in DIAGRAM_SLUGS:
        svg, size = normalize_svg((src_dir / f"{slug}.svg").read_text(errors="ignore"))
        SVG_SIZE[slug] = size
        (out_dir / f"{slug}.svg").write_text(svg)
        mmd = src_dir / f"{slug}.mmd"
        if mmd.exists():
            (out_dir / f"{slug}.mmd").write_text(redact(mmd.read_text(errors="ignore")))
    used_in = {}
    for ch in CHAPTERS:
        for slug in re.findall(r"\.\./diagrams/([\w-]+)\.svg", ch["body"]):
            used_in.setdefault(slug, [])
            if ch not in used_in[slug]:
                used_in[slug].append(ch)
    index_entries = []
    for i, slug in enumerate(DIAGRAM_ORDER):
        out = f"diagrams/{slug}.html"
        title = diagram_title(slug)
        question = DIAGRAM_INFO.get(slug, {}).get("question", "")
        badge = DIAGRAM_BADGES.get(slug)
        badge_html = f'<p class="tag-line"><span class="tag {badge[1]}">{esc(badge[0])}</span></p>' if badge else ""
        mmd = src_dir / f"{slug}.mmd"
        source = ""
        if mmd.exists():
            source = (
                '<details class="mmd"><summary>Show the Mermaid source</summary>'
                f"<pre><code>{esc(redact(mmd.read_text(errors='ignore')))}</code></pre></details>"
            )
        uses = used_in.get(slug, [])
        uses_html = ""
        if uses:
            items = "".join(
                f'<li><a href="{rel_link(out, c["out"])}">'
                f'{esc("Overview" if c["n"] == 0 else str(c["n"]) + ". " + c["title"])}</a></li>'
                for c in uses
            )
            uses_html = f'<h2 id="in-the-walkthrough">In the walkthrough</h2><ul>{items}</ul>'
        prev_slug = DIAGRAM_ORDER[i - 1] if i > 0 else None
        next_slug = DIAGRAM_ORDER[i + 1] if i + 1 < len(DIAGRAM_ORDER) else None
        nav_cells = ""
        if prev_slug:
            nav_cells += (f'<a class="prev" href="{prev_slug}.html"><span>\u2190 Previous</span>'
                          f"<strong>{esc(diagram_title(prev_slug))}</strong></a>")
        if next_slug:
            nav_cells += (f'<a class="next" href="{next_slug}.html"><span>Next \u2192</span>'
                          f"<strong>{esc(diagram_title(next_slug))}</strong></a>")
        catalog = rel_link(out, REF["diagrams/README.md"]["out"])
        body = (
            f'<article class="doc wide"><p class="crumbs"><a href="index.html">Diagrams</a> / '
            f'{esc(DIAGRAM_GROUP_OF.get(slug, "Other views"))}</p>'
            f"<h1>{esc(title)}</h1>"
            + (f'<p class="lede">{esc(question)}</p>' if question else "")
            + badge_html
            + figure_html(slug, f"{slug}.svg", "", title,
                          "Mermaid source is authoritative. The SVG records a hash of its source, "
                          "configuration, and renderer version.", hero=True)
            + uses_html
            + '<h2 id="source">Source</h2>'
            + f'<p><a href="{slug}.svg">Open the SVG</a> \u00b7 <a href="{slug}.mmd">Download the Mermaid source</a>'
            + f' \u00b7 <a href="{catalog}">How diagrams are maintained</a></p>'
            + source
            + f'</article><nav class="pager" aria-label="Diagrams">{nav_cells}</nav>'
        )
        (OUT / out).write_text(page(out=out, title=f"{title} diagram", body=body, kind="diagram",
                                    description=question))
        index_entries.append({
            "t": title, "u": out, "k": "Diagram", "h": "", "x": question, "w": 3,
            "b": question + " " + _mermaid_labels(mmd),
        })

    sections, toc = [], []
    groups = DIAGRAM_GROUPS + [("Other views", "", [s for s in DIAGRAM_ORDER if s not in DIAGRAM_GROUP_OF])]
    for group, note, slugs in groups:
        present = [s for s in slugs if s in SVG_SIZE]
        if not present:
            continue
        gid = slugify(group)
        toc.append((2, gid, group))
        cards = []
        for slug in present:
            question = DIAGRAM_INFO.get(slug, {}).get("question", "")
            badge = DIAGRAM_BADGES.get(slug)
            badge_html = f'<span class="tag {badge[1]}">{esc(badge[0])}</span>' if badge else ""
            cards.append(
                f'<a class="g-card{" feature" if slug == "anios-system" else ""}" href="{slug}.html"><span class="g-thumb">'
                f'<img src="{slug}.svg" alt="" loading="lazy" decoding="async"></span>'
                f'<span class="g-text"><strong>{esc(diagram_title(slug))}</strong>'
                f"<span>{esc(question)}</span>{badge_html}</span></a>"
            )
        sections.append(f'<h2 id="{gid}">{esc(group)}</h2>' + (f"<p>{esc(note)}</p>" if note else "")
                        + f'<div class="gallery">{"".join(cards)}</div>')
    catalog = rel_link("diagrams/index.html", REF["diagrams/README.md"]["out"])
    body = (
        '<article class="doc wide"><p class="eyebrow">Diagrams as code</p><h1>Diagrams</h1>'
        f'<p class="lede">{len(SVG_SIZE)} views of the system, each answering one engineering question. '
        "Select one to explore it full screen. Mermaid sources are authoritative, and every rendered SVG "
        "carries a hash of its source.</p>"
        + "".join(sections)
        + f'<p class="src">Maintenance rules and the full catalog: <a href="{catalog}">Diagram catalog</a>. '
        'The <a href="../architecture-full.html">architecture atlas</a> shows every view on one page.</p></article>'
    )
    (OUT / "diagrams" / "index.html").write_text(page(
        out="diagrams/index.html", title="Diagrams", body=body, kind="gallery",
        description="Every AniOS architecture diagram, grouped by the question it answers.", toc=toc))
    return index_entries


# ---------------------------------------------------------------- atlas
# Publishes the previous self-contained atlas, with current diagrams and corrected labels.
def build_atlas() -> None:
    t = (DOCS / "architecture.html").read_text(errors="ignore")

    def splice(m):
        name, svg_id = m.group(2), m.group(4)
        f = DOCS / "diagrams" / f"{name}.svg"
        if not f.exists():
            return m.group(0)
        svg = f.read_text(errors="ignore")
        svg = svg[svg.index("<svg"):].strip()
        if svg.count("<svg") != 1:
            return m.group(0)
        return m.group(1) + svg.replace("my-svg", svg_id) + m.group(5)

    t = re.sub(
        r'(<section class="d" id="([^"]+)"[^>]*>.*?<div class="canvas">)(<svg id="(diagram\d+)".*?</svg>)(</div>)',
        splice, t, flags=re.S)
    t = redact(t)
    t = t.replace(
        "background:color-mix(in srgb,var(--ground) 92%,transparent);\n     backdrop-filter:blur(8px);",
        "background:var(--ground);",
    )
    t = t.replace(
        "</style>",
        ".canvas foreignObject{overflow:visible}.canvas .label,.canvas .nodeLabel{overflow:visible}"
        ".hist-note{color:var(--muted);font-size:.82rem;margin:.6rem 0 0}</style>",
        1,
    )
    t = t.replace(
        "Typed candidates against visible approval and no persistence authority",
        "Typed candidates, saved automatically, with no persistence authority in the model",
    )
    t = t.replace(
        "Why nothing is remembered until a person approves it.",
        "What is saved without an approval step, and what the model may never decide.",
    )
    t = t.replace(
        '<section class="d" id="ml-serving-design" data-diagram>\n<header class="dh">',
        '<section class="d" id="ml-serving-design" data-diagram>\n<header class="dh">'
        '<p class="hist-note"><strong>Historical configuration.</strong> These are the FP8 serving '
        "numbers, not re-measured for the final runtime.</p>",
    )
    t = t.replace(
        "<title>AniOS architecture &mdash; current diagrams</title>",
        "<title>Architecture atlas \u00b7 AniOS</title>",
    )
    t = t.replace(
        "AniOS &middot; canonical suite &middot; 33 diagrams synchronized",
        "AniOS &middot; architecture atlas &middot; frozen November 2026",
    )
    bar = (
        '<div style="border:1px solid var(--rule);background:var(--accent-soft);border-radius:10px;'
        'padding:14px 18px;margin:0 0 28px;font-size:.95rem;line-height:1.55">'
        "<strong>Architecture atlas.</strong> Every diagram on one page, each with its own zoom controls. "
        'For the guided tour, start with the <a href="index.html">architecture walkthrough</a>. '
        "The diagrams describe the system as built; the ML serving view records the earlier FP8 configuration."
        '<br><a href="index.html">Walkthrough</a> \u00b7 <a href="diagrams/index.html">Diagram gallery</a> \u00b7 '
        '<a href="reference/index.html">Reference library</a> \u00b7 '
        '<a href="reference/adr/index.html">Decision records</a> \u00b7 <a href="search.html">Search</a></div>'
    )
    t = t.replace('<div class="wrap">', '<div class="wrap">' + bar, 1)

    def fix(m):
        path, sep, anchor = m.group(1).partition("#")
        return f'href="{site_target(posixpath.normpath(path))}{sep}{anchor}"'

    t = re.sub(r'href="([^"]+\.md(?:#[^"]*)?)"', fix, t)
    t = _atlas_in_gallery_order(t)
    (OUT / "architecture-full.html").write_text(t)


# Reorders the atlas sections and its jump links: AniOS views in gallery order with the
# full system first, then the long ML design essay, then the separate market system.
def _atlas_in_gallery_order(t: str) -> str:
    secs = list(re.finditer(r'<section class="d[^"]*" id="([^"]+)"[^>]*>.*?</section>', t, re.S))
    if not secs or any(m.group(0).count("<section") != 1 for m in secs):
        return t
    blocks = {m.group(1): m.group(0) for m in secs}
    market = {s for g, _, slugs in DIAGRAM_GROUPS if g.startswith("Market research") for s in slugs}
    order = [s for s in DIAGRAM_ORDER if s in blocks and s not in market]
    order += [s for s in blocks if s not in order and s not in market and s != "ml-system-design"]
    order += ["ml-system-design"] if "ml-system-design" in blocks else []
    order += [s for s in DIAGRAM_ORDER if s in blocks and s in market]
    t = t[:secs[0].start()] + "\n\n".join(blocks[s] for s in order) + t[secs[-1].end():]
    nav = re.search(r'<nav class="jump">(.*?)</nav>', t, re.S)
    if nav:
        anchors = {m.group(1): m.group(0) for m in re.finditer(r'<a href="#([^"]+)">.*?</a>', nav.group(1))}
        ordered = [anchors[s] for s in order if s in anchors] + [a for s, a in anchors.items() if s not in order]
        t = t[:nav.start(1)] + "\n".join(ordered) + t[nav.end(1):]
    return t


# ---------------------------------------------------------------- indexes
# Summarises an ADR's status as a short label and a colour class. Text that is
# not a status line (a brief's opening paragraph) is read for acceptance only.
def adr_status(text: str, status_line: bool = True):
    low = re.sub(r"\s+", " ", text.lower())
    if "superseded" in low:
        return "Superseded", "old"
    if "not yet an accepted decision" in low or "not yet accepted" in low:
        return "Brief, not decided", "wait"
    if not status_line:
        return ("Accepted", "ok") if "accepted" in low else ("Recorded", "")
    if "off by default" in low:
        return "Built, off by default", "wait"
    negative = re.search(r"not (?:yet )?(?:implemented|built)", low)
    positive = re.search(r"implemented|deployed|verified|scaffolded",
                         re.sub(r"not (?:yet )?(?:implemented|built)", "", low))
    if "partially runtime verified" in low:
        return "Built, partly verified", "wait"
    if "partial" in low or (negative and positive):
        return "Partly implemented", "wait"
    if negative:
        return "Accepted, not built", "wait"
    if positive:
        return "Implemented", "ok"
    if "accepted" in low:
        return "Accepted", "ok"
    return "Recorded", ""


# Writes the decision-record index: number, decision, status, and date.
def build_adr_index() -> None:
    out = "reference/adr/index.html"
    rows, briefs = [], []
    for src in ADR_RECORDS + ADR_BRIEFS:
        text = REF[src]["text"]
        href = rel_link(out, REF[src]["out"])
        number = src[4:8]
        title = re.sub(r"^(?:ADR\s*)?\d{4}\s*[:\-\u2013\u2014]\s*", "", REF[src]["title"])
        if title.startswith("supporting detail:"):
            title = title[len("supporting detail:"):].strip()
            title = title[:1].upper() + title[1:]
        if src in ADR_BRIEFS:
            briefs.append(f'<li><a href="{esc(href)}">{esc(title)}</a><span class="f">ADR {number}</span></li>')
            continue
        m = (re.search(r"## Status\s*\n+([^\n]+(?:\n[^\n#][^\n]*)*)", text)
             or re.search(r"^- Status:\s*(.+)$", text, re.M)
             or re.search(r"Status:\s*([^\n]+)", text))
        if m:
            label, cls = adr_status(m.group(1))
        else:
            opening = re.search(r"^# .*?\n\n(.+?)(?:\n\n|$)", text, re.S)
            label, cls = adr_status(opening.group(1) if opening else "", status_line=False)
        rows.append(
            f'<tr><td>{number}</td><td><a href="{esc(href)}">{esc(title)}</a></td>'
            f'<td><span class="status {cls}">{label}</span></td><td>{ADR_WRITTEN.get(number, "")}</td></tr>'
        )
    briefs_html = ""
    if briefs:
        briefs_html = ('<h2 id="supporting-briefs">Supporting briefs</h2>'
                       "<p>Evidence kept beside a decision record.</p>"
                       f'<ul class="doc-list">{"".join(briefs)}</ul>')
    body = (
        '<article class="doc wide"><p class="eyebrow">Reference</p><h1>Decision records</h1>'
        f'<p class="lede">{len(rows)} decision records, numbered in the order they were written. Each states the '
        "context, the choice, and its consequences. Superseded records are kept, so the reasoning behind every "
        "change survives.</p>"
        '<div class="table-wrap"><table class="adr-table"><thead><tr><th>ADR</th><th>Decision</th>'
        "<th>Status</th><th>Written</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
        + briefs_html + "</article>"
    )
    (OUT / "reference" / "adr").mkdir(parents=True, exist_ok=True)
    (OUT / out).write_text(page(out=out, title="Decision records", body=body, kind="adr",
                                description="Every AniOS architecture decision record, with status and date."))


# Writes a list of documents with descriptions and source paths.
def doc_list(out: str, sources: list, describe: bool = True) -> str:
    items = []
    for src in sources:
        info = REF[src]
        d = blurb(info["text"]) if describe else ""
        items.append(
            f'<li><a href="{esc(rel_link(out, info["out"]))}">{esc(info["title"])}</a>'
            f'<span class="f">docs/{esc(src)}</span>' + (f'<span class="d">{esc(d)}</span>' if d else "") + "</li>"
        )
    return f'<ul class="doc-list">{"".join(items)}</ul>'


# Writes the reference library landing page.
def build_library() -> None:
    out = "reference/index.html"
    decisions = len(ADR_RECORDS)
    cards = [
        ("reference/adr/index.html", "Decision records", f"{decisions} ADRs with status and the date each was written."),
        ("diagrams/index.html", "Diagrams", f"{len(DIAGRAM_SLUGS)} views, each answering one engineering question."),
        ("architecture-full.html", "Architecture atlas", "Every diagram on one page, with zoom controls."),
        ("reference/research/index.html", "Research", f"{len(RESEARCH)} research notes, plans, and results."),
        ("evals/index.html", "Model evaluations", "Recorded evaluation runs and results."),
        ("reference/all-documents.html", "All documents", f"Every one of the {len(ALL_MD)} documents under docs/."),
    ]
    card_html = "".join(
        f'<a class="lib-card" href="{esc(rel_link(out, t))}"><strong>{esc(label)}</strong><span>{esc(desc)}</span></a>'
        for t, label, desc in cards
    )
    grouped = {}
    for src, _, group in CORE:
        grouped.setdefault(group, []).append(src)
    grouped.setdefault("Market research (separate system)", []).extend(TRADING)
    sections, toc = [], []
    for group, members in grouped.items():
        gid = slugify(group)
        toc.append((2, gid, group))
        note = GROUP_NOTES.get(group, "")
        sections.append(f'<h2 id="{gid}">{esc(group)}</h2>' + (f"<p>{esc(note)}</p>" if note else "")
                        + doc_list(out, members))
    body = (
        '<article class="doc wide"><p class="eyebrow">Reference</p><h1>Reference library</h1>'
        '<p class="lede">The complete documentation behind the walkthrough: design documents, decision records, '
        "diagrams, research, and evaluations, published as written. Historical records are labelled rather than "
        f'removed.</p><div class="lib-grid">{card_html}</div>' + "".join(sections) + "</article>"
    )
    (OUT / out).write_text(page(out=out, title="Reference library", body=body, kind="library",
                                description="The complete AniOS documentation set.", toc=toc))


# Writes the research index, grouped by folder.
def build_research_index() -> None:
    out = "reference/research/index.html"
    folders = {}
    for src in RESEARCH:
        folders.setdefault(posixpath.dirname(src), []).append(src)
    sections, toc = [], []
    for folder in sorted(folders):
        name = folder.split("/", 1)[1] if "/" in folder else "General"
        gid = slugify(name) or "general"
        toc.append((2, gid, name))
        sections.append(f'<h2 id="{gid}">{esc(name)}</h2>' + doc_list(out, folders[folder], describe=False))
    body = (
        '<article class="doc wide"><p class="eyebrow">Reference</p><h1>Research</h1>'
        f'<p class="lede">{len(RESEARCH)} research notes, plans, preregistrations, and results, kept as written. '
        "These are historical records.</p>" + "".join(sections) + "</article>"
    )
    (OUT / out).parent.mkdir(parents=True, exist_ok=True)
    (OUT / out).write_text(page(out=out, title="Research", body=body, kind="library",
                                toc=toc if len(toc) <= 40 else []))


# Writes the index of every published document.
def build_all_documents() -> None:
    out = "reference/all-documents.html"
    groups = {}
    for src in ALL_MD:
        groups.setdefault(REF[src]["group"], []).append(src)
    preferred = list(dict.fromkeys([g for _, _, g in CORE] + ["Decision records", "Research", "Documents"]))
    order = [g for g in preferred if g in groups] + [g for g in groups if g not in preferred]
    sections, toc = [], [(2, "walkthrough", "Walkthrough")]
    for group in order:
        gid = slugify(group)
        toc.append((2, gid, group))
        sections.append(f'<h2 id="{gid}">{esc(group)}</h2>' + doc_list(out, groups[group], describe=False))
    walkthrough = "".join(
        f'<li><a href="{rel_link(out, c["out"])}">{esc(c["title"] if c["n"] else "Overview")}</a>'
        f'<span class="f">docs/{esc(c["src"])}</span></li>'
        for c in CHAPTERS
    )
    body = (
        '<article class="doc wide"><p class="eyebrow">Reference</p><h1>All documents</h1>'
        f'<p class="lede">Every one of the {len(ALL_MD)} documents under docs/, plus the walkthrough. '
        "Nothing is curated out.</p>"
        f'<h2 id="walkthrough">Walkthrough</h2><ul class="doc-list">{walkthrough}</ul>' + "".join(sections) + "</article>"
    )
    (OUT / out).write_text(page(out=out, title="All documents", body=body, kind="library", toc=toc))


# ---------------------------------------------------------------- main
# Builds the whole site into OUT.
def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copytree(HERE / "assets", OUT / "assets")
    (OUT / ".nojekyll").write_text("")

    search_index = build_diagrams()

    for i, ch in enumerate(CHAPTERS):
        prev = CHAPTERS[i - 1] if i > 0 else None
        nxt = CHAPTERS[i + 1] if i + 1 < len(CHAPTERS) else None
        body = render_chapter(ch)
        eyebrow = ch["eyebrow"] if ch["n"] == 0 else f'Chapter {ch["n"]} \u00b7 {ch["eyebrow"]}'
        article = (
            f'<article class="doc chapter"><p class="eyebrow">{esc(eyebrow)}</p><h1>{esc(ch["title"])}</h1>'
            f'<p class="lede">{esc(ch["summary"])}</p>{body}</article>' + pager(ch["out"], prev, nxt)
        )
        title = "AniOS \u00b7 Architecture walkthrough" if ch["n"] == 0 else ch["title"]
        toc = toc_entries(body, (2,) if ch["n"] == 0 else (2, 3))
        (OUT / ch["out"]).write_text(page(out=ch["out"], title=title, body=article, kind="chapter",
                                          description=ch["summary"], toc=toc, prev=prev, nxt=nxt))
        search_index.append({
            "t": ch["title"] if ch["n"] else "Overview", "u": ch["out"], "k": "Walkthrough",
            "h": " ".join(t for _, _, t in toc), "x": ch["summary"], "b": plain_text(body), "w": 8,
        })

    for src in ALL_MD:
        info = REF[src]
        dest = OUT / info["out"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        body = render_reference(src)
        if src.startswith("adr/"):
            kind = "adr"
            crumbs = f'<a href="{rel_link(info["out"], "reference/adr/index.html")}">Decision records</a>'
        elif src.startswith(("research/", "trading/")):
            kind = "research"
            target = "reference/research/index.html" if src.startswith("research/") else "reference/index.html"
            crumbs = f'<a href="{rel_link(info["out"], target)}">{"Research" if src.startswith("research/") else "Reference"}</a>'
        else:
            kind = "ref"
            crumbs = (f'<a href="{rel_link(info["out"], "reference/index.html")}">Reference</a> / '
                      f'{esc(info["group"])}')
        article = (
            f'<article class="doc ref"><p class="crumbs">{crumbs}</p>{body}'
            f'<p class="src">Source: <a href="{REPO_BLOB}docs/{esc(src)}"><code>docs/{esc(src)}</code></a></p></article>'
        )
        entries = toc_entries(body, (2,))
        dest.write_text(page(out=info["out"], title=info["title"], body=article, kind=kind,
                             description=blurb(info["text"]), toc=entries if 2 <= len(entries) <= 60 else []))
        text = redact(info["text"])
        search_index.append({
            "t": info["title"], "u": info["out"], "k": info["group"],
            "h": " ".join(re.findall(r"^#{1,3}\s+(.+)$", text, re.M)[:25]),
            "x": blurb(info["text"]),
            "b": re.sub(r"\s+", " ", re.sub(r"[#>*`|\[\]()_]", " ", text)).strip()[:5000],
            "w": 2 if src in CORE_LABEL else 1 if src.startswith("adr/") else 0,
        })

    build_atlas()
    search_index.append({"t": "Architecture atlas", "u": "architecture-full.html", "k": "Reference", "h": "",
                         "x": "Every diagram on one page, with zoom controls.",
                         "b": "architecture atlas every diagram on one page zoom", "w": 2})
    build_adr_index()
    build_library()
    build_research_index()
    build_all_documents()

    evals_src = DOCS / "evals"
    if evals_src.exists():
        shutil.copytree(evals_src, OUT / "evals")
        for f in (OUT / "evals").rglob("*"):
            if f.is_file() and f.suffix in (".html", ".json", ".md", ".txt", ".csv"):
                f.write_text(redact(f.read_text(errors="ignore")))
        search_index.append({"t": "Model evaluations", "u": "evals/index.html", "k": "Reference", "h": "",
                             "x": "Recorded evaluation runs and results.",
                             "b": "model evaluations results runs routing matrix", "w": 2})

    search_body = (
        '<article class="doc wide"><p class="eyebrow">Search</p><h1>Search the documentation</h1>'
        '<div class="s-box"><input id="s-input" type="search" placeholder="Try: lease, KV cache, grounding, restore" '
        'aria-label="Search the documentation" autocomplete="off" spellcheck="false"></div>'
        '<div id="s-results" aria-live="polite"><noscript><p>Search needs JavaScript. The '
        '<a href="reference/all-documents.html">document index</a> lists everything.</p></noscript></div></article>'
    )
    (OUT / "search.html").write_text(page(out="search.html", title="Search", body=search_body, kind="search"))
    (OUT / "search-index.json").write_text(json.dumps(search_index, separators=(",", ":")))

    missing = (
        '<article class="doc"><p class="eyebrow">Not found</p><h1>That page does not exist</h1>'
        '<p class="lede">The documentation is now a walkthrough and a reference library. Try the '
        '<a href="index.html">overview</a>, the <a href="reference/index.html">reference library</a>, '
        'or <a href="search.html">search</a>.</p></article>'
    )
    (OUT / "404.html").write_text(page(out="404.html", title="Not found", body=missing, kind="search", base=SITE_BASE))

    pages = len(list(OUT.rglob("*.html")))
    print(f"site built at {OUT}: {pages} pages, {len(CHAPTERS)} walkthrough pages, "
          f"{len(ALL_MD)} reference documents, {len(SVG_SIZE)} diagrams")


if __name__ == "__main__":
    main()
