#!/usr/bin/env python3
"""mkpdf: Markdown or HTML in, print-quality PDF out, then checked.

One tool for every PDF built from text: reading copies, briefs, memos, meeting handouts,
source lists, registers. It replaces a pile of one-off build scripts that each re-solved the
same problems (footers, page numbers, tables across pages, fonts, footnotes) and each learned
the same lessons separately.

Pipeline: markdown-it-py (CommonMark, so two-space nested lists and emphasis that wraps a line
break both work) -> HTML -> WeasyPrint with a CSS theme. Themes live in ../themes and fonts
ship in ../fonts, so output does not depend on what the machine has installed.

A build is not done when the file exists. `build` runs `check` on the result: page count,
words per page, Markdown that leaked through unrendered, missing images, unembedded fonts.
A converter that "succeeds" while printing literal asterisks into the PDF is the failure this
exists to catch.

Commands:
  build SRC [options]      render SRC (.md, .markdown, .txt, .html, .htm), then check it
  check PDF [--source SRC] check an existing PDF
  preview PDF              page PNGs plus a contact sheet, for looking at the layout
  themes                   list the themes
  doctor                   dependency check, with install commands for this OS
  selftest                 build the bundled sample in every theme and verify the output

Exit codes: 0 ok, 1 input or render error, 2 missing dependency, 3 over --max-pages,
4 check failed, 5 refused (--no-em-dash and the source has em dashes).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import html as _html
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
THEMES_DIR = SKILL_DIR / "themes"
FONTS_DIR = SKILL_DIR / "fonts"
SAMPLE = SKILL_DIR / "examples" / "sample.md"

GENERATOR = "mkpdf"
EM_DASH = "\u2014"

EXIT_OK, EXIT_INPUT, EXIT_DEPS, EXIT_BUDGET, EXIT_CHECK, EXIT_REFUSED = 0, 1, 2, 3, 4, 5

# Front-matter keys, and the CLI flag each one mirrors. The CLI wins when both are set.
META_KEYS = {
    "title", "subtitle", "author", "date", "label", "header", "footer", "theme", "paper",
    "toc", "cover", "break", "endnotes", "justify", "base-size", "max-pages", "mark-sources",
    "to", "from", "cc", "re", "subject", "lang",
}
PAPER = {"letter": "Letter", "a4": "A4", "legal": "Legal", "a5": "A5"}


class BuildError(Exception):
    def __init__(self, msg: str, code: int = EXIT_INPUT):
        super().__init__(msg)
        self.code = code


# --------------------------------------------------------------------------- utilities

def say(msg: str = "") -> None:
    # Output piped into `head` must not abort a build halfway through its check: the exit
    # code is the result, so keep working when the reader stops listening.
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        try:
            sys.stdout = open(os.devnull, "w")
        except OSError:
            pass


def truthy(v) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "yes", "on", "y"}


def esc(s: str) -> str:
    return _html.escape(s or "", quote=True)


def strip_tags(s: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", "", s or ""))


def slugify(text: str, used: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "section"
    slug, n = base, 2
    while slug in used:
        slug, n = f"{base}-{n}", n + 1
    used.add(slug)
    return slug


NONE_DESC = ("HTML that brings its own complete stylesheet, such as a compendium. Adds only the "
             "bundled fonts, the PDF metadata and the checks: no page furniture, no styling.")


def themes() -> dict:
    """name -> (path, one-line description). `none` is built in and has no file."""
    out = {}
    for p in sorted(THEMES_DIR.glob("*.css")):
        if p.stem in ("base", "fonts"):
            continue
        first = p.read_text(encoding="utf-8").split("\n", 1)[0]
        m = re.match(r"/\*\s*theme:\s*([\w-]+)\s*\|\s*(.*?)\s*\*/", first)
        out[p.stem] = (p, m.group(2) if m else "")
    out["none"] = (None, NONE_DESC)
    return out


def split_front_matter(text: str) -> tuple[dict, str]:
    """Strip a leading `---` block of simple `key: value` lines.

    Only a block whose every line is a key: value pair counts, so a document that merely
    opens with a horizontal rule is left alone.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, min(len(lines), 80)):
        if lines[i].strip() in ("---", "..."):
            meta = {}
            for ln in lines[1:i]:
                if not ln.strip() or ln.lstrip().startswith("#"):
                    continue
                m = re.match(r"^([A-Za-z][\w-]*)\s*:\s*(.*)$", ln)
                if not m:
                    return {}, text
                k, v = m.group(1).lower(), m.group(2).strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                meta[k] = v
            unknown = sorted(set(meta) - META_KEYS)
            if unknown:
                say(f"  note: front matter keys ignored: {', '.join(unknown)}")
            return {k: v for k, v in meta.items() if k in META_KEYS}, "\n".join(lines[i + 1:])
    return {}, text


# --------------------------------------------------------------------------- dependencies

def pip_cmd(pkg: str) -> str:
    # Inside a virtual environment --user is refused; outside one it keeps system Python clean.
    user = "" if sys.prefix != sys.base_prefix else " --user"
    return f"{sys.executable} -m pip install{user} {pkg}"


def need(module: str, pip_name: str):
    try:
        return __import__(module)
    except ImportError:
        raise BuildError(f"missing Python package '{pip_name}'. Install: {pip_cmd(pip_name)}"
                         f"   (or run: mkpdf.py doctor)", EXIT_DEPS)


def load_weasyprint():
    try:
        import weasyprint  # noqa: F401
        from weasyprint import HTML
        from weasyprint.text.fonts import FontConfiguration
    except ImportError as e:
        raise BuildError(f"WeasyPrint is not importable ({e}). Run: mkpdf.py doctor", EXIT_DEPS)
    except OSError as e:  # Pango or its libraries missing
        raise BuildError(f"WeasyPrint is installed but its system libraries are not "
                         f"({e}). Run: mkpdf.py doctor", EXIT_DEPS)
    return weasyprint, HTML, FontConfiguration


# --------------------------------------------------------------------------- markdown

SRC_BRACKET = re.compile(r"\[([^\[\]]{2,80})\]")
SRC_LIKE = re.compile(r"\d|U\.S\.C\.|C\.F\.R\.|\bv\.\s|\bNo\.\s|\bibid\b|\bid\.", re.I)
BARE_URL = re.compile(r"(?<![\w/=])(https?://[^\s<>\"'\])]+[^\s<>\"'\]).,;:!?])")


def make_markdown(mark_sources: bool):
    need("markdown_it", "markdown-it-py")
    need("mdit_py_plugins", "mdit-py-plugins")
    from markdown_it import MarkdownIt
    from markdown_it.common.utils import escapeHtml
    from mdit_py_plugins.deflist import deflist_plugin
    from mdit_py_plugins.footnote import footnote_plugin
    from mdit_py_plugins.tasklists import tasklists_plugin

    md = (MarkdownIt("commonmark", {"html": True, "typographer": False})
          .enable(["table", "strikethrough"])
          .use(footnote_plugin).use(tasklists_plugin).use(deflist_plugin))

    def mark(m):
        return f'<span class="mk-src">{m.group(0)}</span>' if SRC_LIKE.search(m.group(1)) else m.group(0)

    def render_text(self, tokens, idx, options, env):
        raw = tokens[idx].content
        inside_link = False
        for t in reversed(tokens[:idx]):
            if t.type == "link_close":
                break
            if t.type == "link_open":
                inside_link = True
                break
        # Split the RAW text into URL and prose pieces, then escape each piece. Matching on
        # already-escaped text swallowed entities like &quot; into the link.
        pieces, pos = [], 0
        if not inside_link:
            # Bare URLs become links, so a pasted source list is clickable in the PDF.
            for m in BARE_URL.finditer(raw):
                pieces.append((False, raw[pos:m.start()]))
                pieces.append((True, m.group(1)))
                pos = m.end()
        pieces.append((False, raw[pos:]))
        out = []
        for is_url, piece in pieces:
            e = escapeHtml(piece)
            if is_url:
                out.append(f'<a href="{e}">{e}</a>')
            else:
                out.append(SRC_BRACKET.sub(mark, e) if mark_sources else e)
        return "".join(out)

    md.add_render_rule("text", render_text)
    return md


def inline_plain(tok) -> str:
    out = []
    for c in tok.children or []:
        if c.type in ("text", "code_inline"):
            out.append(c.content)
        elif c.type in ("softbreak", "hardbreak"):
            out.append(" ")
        elif c.type == "image":
            out.append(inline_plain(c))
    return "".join(out).strip()


def md_to_html(text: str, opts: dict) -> dict:
    """Markdown -> body HTML plus what the page furniture needs.

    Returns dict(body, title_html, title_text, standfirst, headings, n_h1, notes).
    """
    md = make_markdown(opts["mark_sources"])
    env: dict = {}
    tokens = md.parse(text, env)

    # Heading ids, for the contents page and its page numbers.
    used: set = set()
    headings = []
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            plain = inline_plain(tokens[i + 1])
            hid = slugify(plain, used)
            t.attrSet("id", hid)
            headings.append({"level": int(t.tag[1]), "text": plain, "id": hid, "index": i})

    top_h1 = [h for h in headings if h["level"] == 1 and tokens[h["index"]].level == 0]
    title_tok = standfirst_tok = None
    title_text = None
    drop = set()

    # A sole H1 that opens the document is its title: lift it into the title block or cover.
    first_block = next((i for i, t in enumerate(tokens) if t.level == 0 and t.nesting >= 0), None)
    if len(top_h1) == 1 and first_block is not None and top_h1[0]["index"] == first_block:
        h = top_h1[0]
        title_tok, title_text = tokens[h["index"] + 1], h["text"]
        drop.update({h["index"], h["index"] + 1, h["index"] + 2})
        headings = [x for x in headings if x is not h]
        j = h["index"] + 3
        # The paragraph right under the title is the standfirst.
        if opts["standfirst"] and j + 2 < len(tokens) and tokens[j].type == "paragraph_open" and tokens[j].level == 0:
            standfirst_tok = tokens[j + 1]
            drop.update({j, j + 1, j + 2})

    notes = {"count": 0, "repeated": 0, "mode": "page" if not opts["endnotes"] else "end"}
    fn_html: dict = {}
    if env.get("footnotes"):
        # Render each note's own tokens once, then place it at its reference.
        k = 0
        while k < len(tokens):
            t = tokens[k]
            if t.type == "footnote_open":
                fid = t.meta["id"]
                depth, m = 1, k + 1
                while m < len(tokens) and depth:
                    if tokens[m].type == "footnote_open":
                        depth += 1
                    elif tokens[m].type == "footnote_close":
                        depth -= 1
                    m += 1
                inner = [x for x in tokens[k + 1:m - 1] if x.type != "footnote_anchor"]
                blocks = {x.type for x in inner}
                h = md.renderer.render(inner, md.options, env).strip()
                if blocks & {"bullet_list_open", "ordered_list_open", "table_open", "fence",
                             "code_block", "blockquote_open"} and notes["mode"] == "page":
                    say("  note: a footnote holds a list, table, quote or code block; "
                        "switching to endnotes")
                    notes["mode"] = "end"
                h = re.sub(r"</p>\s*<p>", "<br>", h)
                h = re.sub(r"^<p>|</p>$", "", h.strip())
                # remove anchors left inside paragraphs
                h = re.sub(r'\s*<a href="#fnref[^"]*" class="footnote-backref">.*?</a>', "", h)
                fn_html[fid] = h
                k = m
                continue
            k += 1
        notes["count"] = len(fn_html)

    if notes["mode"] == "page" and fn_html:
        # Page footnotes are numbered by the engine, in document order, one per call. Title,
        # standfirst and body are rendered below in the order they print, so counting calls
        # here reproduces the printed numbers. A repeat reference then says which note it
        # repeats instead of printing the same text twice under a new number.
        first_call: dict = {}
        calls = [0]

        def fn_ref(self, toks, idx, options, env_):
            fid = toks[idx].meta["id"]
            calls[0] += 1
            if fid in first_call:
                notes["repeated"] += 1
                return f'<span class="mk-fn">See note {first_call[fid]}.</span>'
            first_call[fid] = calls[0]
            return f'<span class="mk-fn">{fn_html.get(fid, "")}</span>'

        md.add_render_rule("footnote_ref", fn_ref)
        # The block at the end is no longer needed: every note now sits at its reference.
        in_block = False
        for i, t in enumerate(tokens):
            if t.type == "footnote_block_open":
                in_block = True
            if in_block:
                drop.add(i)
            if t.type == "footnote_block_close":
                in_block = False
    elif fn_html:
        md.add_render_rule("footnote_caption",
                           lambda self, toks, idx, o, e: str(toks[idx].meta["id"] + 1))
        md.add_render_rule("footnote_block_open",
                           lambda self, toks, idx, o, e:
                           '<section class="mk-endnotes"><h2 class="mk-endnotes-title">Notes</h2>\n'
                           '<ol class="footnotes-list">\n')
        md.add_render_rule("footnote_block_close", lambda self, toks, idx, o, e: "</ol>\n</section>\n")

    # Render in print order: title, standfirst, body (see the footnote numbering note above).
    title_html = md.renderer.renderInline(title_tok.children, md.options, env) if title_tok else None
    standfirst = md.renderer.renderInline(standfirst_tok.children, md.options, env) if standfirst_tok else None
    body_tokens = [t for i, t in enumerate(tokens) if i not in drop]
    body = md.renderer.render(body_tokens, md.options, env)

    # Task list checkboxes -> drawn boxes (no reliance on ballot-box glyphs in the font).
    body = re.sub(r'<input class="task-list-item-checkbox" checked="checked" disabled="disabled" type="checkbox">',
                  '<span class="mk-task mk-done"></span>', body)
    body = re.sub(r'<input class="task-list-item-checkbox" disabled="disabled" type="checkbox">',
                  '<span class="mk-task"></span>', body)
    # Manual page breaks.
    body = re.sub(r"<!--\s*page-?break\s*-->", '<div class="mk-pagebreak"></div>', body, flags=re.I)

    n_h1 = sum(1 for h in headings if h["level"] == 1)
    return {"body": body, "title_html": title_html, "title_text": title_text,
            "standfirst": standfirst, "headings": headings, "n_h1": n_h1, "notes": notes}


def code_text(text: str) -> str:
    """Everything inside fenced, indented and inline code, for telling a leak from an example."""
    try:
        from markdown_it import MarkdownIt
    except ImportError:
        return ""
    md = MarkdownIt("commonmark").enable(["table"])
    out = []
    for t in md.parse(text):
        if t.type in ("fence", "code_block"):
            out.append(t.content)
        for c in t.children or []:
            if c.type == "code_inline":
                out.append(c.content)
    return "\n".join(out)


# --------------------------------------------------------------------------- assembly

def build_html(src: Path, meta: dict, opts: dict, conv: dict | None, raw_html: str | None) -> str:
    theme_path = themes()[opts["theme"]][0]
    bare = theme_path is None  # theme none: the document's own CSS is the whole design
    links = [f'<link rel="stylesheet" href="{(THEMES_DIR / "fonts.css").as_uri()}">']
    if not bare:
        links += [f'<link rel="stylesheet" href="{(THEMES_DIR / "base.css").as_uri()}">',
                  f'<link rel="stylesheet" href="{theme_path.as_uri()}">']
    for extra in opts["css"]:
        links.append(f'<link rel="stylesheet" href="{Path(extra).resolve().as_uri()}">')

    dyn = []
    if opts["paper"]:
        dyn.append(f"@page {{ size: {PAPER[opts['paper']]}; }}")
    if opts["base_size"]:
        dyn.append(f"html {{ font-size: {opts['base_size']}pt; }}")
    if opts["justify"]:
        dyn.append(".mk-body p, .mk-body li { text-align: justify; hyphens: auto; }")
    if conv and conv["n_h1"] == 0:
        # No chapters in the body, so the running header follows the sections instead.
        dyn.append(".mk-body h2 { string-set: mk-chapter content(); }")
    brk = opts["break"]
    if brk == "h1":
        dyn.append(".mk-body h1 { break-before: page; }")
    elif brk == "h2":
        dyn.append(".mk-body h2 { break-before: page; } .mk-body > h2:first-of-type { break-before: auto; }")
    elif brk == "none":
        dyn.append(".mk-body h1, .mk-body h2 { break-before: auto; }")
    style = f"<style>{' '.join(dyn)}</style>" if dyn else ""

    title_text = opts["title"] or (conv and conv["title_text"]) or ""
    if not title_text and raw_html is not None:
        m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.I | re.S)
        title_text = strip_tags(m.group(1)).strip() if m else ""
    footer = opts["footer"] if opts["footer"] is not None else (title_text or src.stem.replace("_", " "))
    header = opts["header"] or ""
    strings = (f'<div class="mk-strings"><span class="mk-footer-text">{esc(footer)}</span>'
               f'<span class="mk-header-text">{esc(header)}</span>'
               f'<span class="mk-title-text">{esc(title_text)}</span></div>')

    head_meta = [f"<title>{esc(title_text or src.stem)}</title>",
                 f'<meta name="generator" content="{GENERATOR}">']
    if opts["author"]:
        head_meta.append(f'<meta name="author" content="{esc(opts["author"])}">')
    if opts["subtitle"]:
        head_meta.append(f'<meta name="description" content="{esc(strip_tags(opts["subtitle"]))}">')

    if raw_html is not None:
        doc = raw_html
        inject_head = "\n".join(head_meta[1:] + links)
        if re.search(r"<head[^>]*>", doc, re.I):
            doc = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + "\n" + inject_head, doc, count=1, flags=re.I)
            if not re.search(r"<title>", doc, re.I):
                doc = re.sub(r"(</head>)", lambda m: head_meta[0] + m.group(1), doc, count=1, flags=re.I)
        else:
            doc = f"<!doctype html><html><head><meta charset='utf-8'>{head_meta[0]}{inject_head}</head><body>{doc}</body></html>"
        doc = re.sub(r"(</head>)", lambda m: style + m.group(1), doc, count=1, flags=re.I)
        if not bare and re.search(r"<body[^>]*>", doc, re.I):
            doc = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + strings, doc, count=1, flags=re.I)
        return doc

    title_html = esc(opts["title"]) if opts["title"] else (conv["title_html"] or "")
    parts = []

    memo_rows = [(lab, opts.get(key)) for lab, key in
                 (("To", "to"), ("From", "from"), ("CC", "cc"), ("Date", "date"), ("Re", "re"))]
    is_memo = any(opts.get(k) for k in ("to", "from", "cc", "re"))
    memo = ""
    if is_memo:
        memo = '<table class="mk-memo">' + "".join(
            f"<tr><th>{lab}</th><td>{esc(val)}</td></tr>" for lab, val in memo_rows if val) + "</table>"
    byline_bits = [b for b in (opts["author"], None if is_memo else opts["date"]) if b]
    byline = f'<p class="mk-byline">{" · ".join(esc(b) for b in byline_bits)}</p>' if byline_bits else ""
    label = f'<div class="mk-label">{esc(opts["label"])}</div>' if opts["label"] else ""
    subtitle = f'<p class="mk-subtitle">{esc(opts["subtitle"])}</p>' if opts["subtitle"] else ""
    standfirst = f'<p class="mk-standfirst">{conv["standfirst"]}</p>' if conv["standfirst"] else ""

    if opts["cover"]:
        if not title_html:
            title_html = esc(src.stem.replace("_", " "))
        # The cover is its own named page. The string setters must come AFTER it: anything
        # placed before a named page gets a page of its own, which prints a blank page 1.
        # With a cover, the standfirst is the cover's deck, so page 2 opens clean.
        parts.append(f'<section class="mk-cover">{label}<h1 class="mk-doc-title">{title_html}</h1>'
                     f'<div class="mk-rule"></div>{subtitle}{standfirst}{byline}{memo}</section>')
        parts.append(strings)
    elif title_html or subtitle or standfirst or memo or label:
        h1 = f'<h1 class="mk-doc-title">{title_html}</h1>' if title_html else ""
        parts.append(strings)
        parts.append(f'<header class="mk-title-block">{label}{h1}{subtitle}{standfirst}{byline}{memo}</header>')
    else:
        parts.append(strings)

    if opts["toc"]:
        hs = conv["headings"]
        levels = [1, 2] if conv["n_h1"] >= 1 else [2, 3]
        items = [h for h in hs if h["level"] in levels]
        if items:
            # Plain text, not the heading's HTML: a footnote inside a heading would otherwise
            # print twice, once from the contents page.
            lis = "".join(
                f'<li class="mk-toc-{levels.index(h["level"]) + 1}"><a href="#{h["id"]}">{esc(h["text"])}</a></li>'
                for h in items)
            parts.append(f'<nav class="mk-toc"><h2 class="mk-toc-title">Contents</h2><ul>{lis}</ul></nav>')

    parts.append(f"<main class=\"mk-body\">{conv['body']}</main>")
    lang = esc(opts.get("lang") or "en")
    return (f"<!doctype html><html lang=\"{lang}\"><head><meta charset=\"utf-8\">"
            + "".join(head_meta) + "".join(links) + style + "</head><body>"
            + "\n".join(parts) + "</body></html>")


# --------------------------------------------------------------------------- render

class _Collect(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def render_pdf(html_doc: str, base_url: str, out: Path) -> tuple[int, list[str]]:
    weasyprint, HTML, FontConfiguration = load_weasyprint()
    handler = _Collect()
    log = logging.getLogger("weasyprint")
    log.addHandler(handler)
    try:
        fc = FontConfiguration()
        doc = HTML(string=html_doc, base_url=base_url).render(font_config=fc)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.write_pdf(str(out))
        return len(doc.pages), handler.messages
    finally:
        log.removeHandler(handler)


def made_by_mkpdf(pdf: Path) -> bool | None:
    """True if an existing PDF was written by this tool, False if not, None if unknown."""
    if shutil.which("pdfinfo"):
        r = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
        if r.returncode == 0:
            return bool(re.search(rf"^Creator:\s*{GENERATOR}\b", r.stdout, re.M))
    try:
        from pypdf import PdfReader
        info = PdfReader(str(pdf)).metadata or {}
        return str(info.get("/Creator", "")).startswith(GENERATOR)
    except Exception:
        pass
    try:
        return GENERATOR.encode() in pdf.read_bytes()[-200000:]
    except OSError:
        return None


# --------------------------------------------------------------------------- check

def pdf_pages(pdf: Path) -> int | None:
    if shutil.which("pdfinfo"):
        r = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
        m = re.search(r"^Pages:\s*(\d+)", r.stdout, re.M)
        if m:
            return int(m.group(1))
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except Exception:
        return None


def pdf_text(pdf: Path) -> str | None:
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
    try:
        from pypdf import PdfReader
        # Form feed between pages, as pdftotext does, so callers can split by page.
        return "\f".join((p.extract_text() or "") for p in PdfReader(str(pdf)).pages)
    except Exception:
        return None


def pdf_fonts(pdf: Path) -> list[tuple[str, bool]] | None:
    if not shutil.which("pdffonts"):
        return None
    r = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True)
    fonts = []
    # Columns: name, type (may be two words), encoding, emb, sub, uni, object, generation.
    for ln in r.stdout.splitlines()[2:]:
        parts = ln.split()
        if len(parts) >= 7:
            fonts.append((parts[0].split("+", 1)[-1], parts[-5] == "yes"))
    return fonts


_CMAP: set | None = None


def uncovered_chars(text: str):
    """Characters in the text that no bundled font can draw. fontTools ships with WeasyPrint."""
    global _CMAP
    try:
        from collections import Counter
        from fontTools.ttLib import TTFont
    except ImportError:
        return None
    if _CMAP is None:
        _CMAP = set()
        for f in FONTS_DIR.glob("*.ttf"):
            try:
                _CMAP |= set(TTFont(str(f), lazy=True)["cmap"].getBestCmap().keys())
            except Exception:
                pass
    prose = text
    code = code_text(text)
    if code:
        for block in code.split("\n"):
            if block:
                prose = prose.replace(block, " ")
    return Counter(ch for ch in prose if ord(ch) > 0x20 and ord(ch) not in _CMAP
                   and not (0xFE00 <= ord(ch) <= 0xFE0F))


LEAKS = [
    # (label, pattern, hard): hard = almost never legitimate in rendered prose
    ("unrendered bold markers **", re.compile(r"\*\*"), True),
    ("unresolved footnote reference [^", re.compile(r"\[\^"), True),
    ("unrendered link syntax ](", re.compile(r"\]\((?:https?:|#|/|\.)"), True),
    ("unrendered table row |---", re.compile(r"\|\s*:?-{3,}"), True),
    ("unrendered heading marker #", re.compile(r"^\s*#{1,6}\s+\S", re.M), False),
    ("stray emphasis asterisk", re.compile(r"(?<![\w*])\*(?=[^\s*])|(?<=[^\s*])\*(?![\w*])"), False),
    ("raw HTML tag", re.compile(r"</?(?:div|span|p|br|table|td|tr|sup|section)\b[^>]*>", re.I), False),
]


def check(pdf: Path, source_text: str | None = None, max_pages: int | None = None,
          pages: int | None = None, render_warnings: list[str] | None = None) -> int:
    code = EXIT_OK
    pages = pages or pdf_pages(pdf)
    text = pdf_text(pdf)
    size = pdf.stat().st_size
    say(f"check  {pdf.name}: {pages if pages is not None else '?'} pages, {size / 1024:.0f} KB")

    if text is None:
        say("  text: not checked (install poppler-utils or pypdf; see doctor)")
    else:
        words = len(text.split())
        wpp = words / pages if pages else 0
        say(f"  words: {words:,} ({wpp:.0f} per page)")
        if source_text is not None:
            try:
                src_words = len(strip_tags(make_markdown(False).render(source_text)).split())
            except BuildError:
                src_words = len(source_text.split())
            if src_words and words < 0.9 * src_words:
                say(f"  WARN  the PDF holds {words:,} words and the source {src_words:,}. "
                    f"Content may have been dropped; compare them.")
        code_part = code_text(source_text) if source_text else ""
        for label, pat, hard in LEAKS:
            hits = pat.findall(text)
            allowed = len(pat.findall(code_part)) if code_part else 0
            extra = len(hits) - allowed
            if extra > 0:
                lines = [ln.strip() for ln in text.splitlines() if pat.search(ln)][:4]
                level = "FAIL" if hard else "WARN"
                say(f"  {level}  {label}: {extra} in the PDF"
                    + (" (beyond those inside code in the source)" if allowed else ""))
                for ln in lines:
                    say(f"          > {ln[:110]}")
                if hard:
                    code = EXIT_CHECK

    fonts = pdf_fonts(pdf)
    if fonts is None:
        say("  fonts: not checked (pdffonts not installed)")
    else:
        names = sorted({f for f, _ in fonts})
        unembedded = sorted({f for f, e in fonts if not e})
        say(f"  fonts: {', '.join(names) if names else 'none'}")
        # Bundled faces embed under their MK family names; anything else came from the system,
        # either as the code font or to draw characters the bundled fonts lack.
        system = [n for n in names if not n.startswith("MK")]
        if system:
            say(f"  note  system fonts used (code, nested-list bullets, or characters the bundled "
                f"fonts lack): {', '.join(system)}")
        if unembedded:
            say(f"  FAIL  fonts not embedded: {', '.join(unembedded)}")
            code = EXIT_CHECK
    if source_text:
        missing = uncovered_chars(source_text)
        if missing:
            shown = ", ".join(f"{ch} U+{ord(ch):04X} x{n}" for ch, n in missing.most_common(8))
            say(f"  note  characters the bundled fonts lack, drawn by a system font if one has them, "
                f"else as empty boxes: {shown}")

    for w in dict.fromkeys(render_warnings or []):
        if "Failed to load image" in w or "Failed to load" in w:
            say(f"  FAIL  {w}")
            code = EXIT_CHECK
        elif any(s in w for s in ("Ignored", "Unsupported", "unknown")):
            say(f"  note  {w}")
        else:
            say(f"  WARN  {w}")

    if max_pages and pages and pages > max_pages:
        say(f"  OVER  {pages} pages against a budget of {max_pages}. Cut or tighten the source.")
        code = code or EXIT_BUDGET
    if code == EXIT_OK:
        say("  ok")
    return code


# --------------------------------------------------------------------------- preview

def preview(pdf: Path, outdir: Path | None = None, dpi: int = 50, first: int | None = None,
            last: int | None = None) -> Path | None:
    outdir = outdir or pdf.with_suffix(".preview")
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("page-*.png"):
        old.unlink()
    if not shutil.which("pdftoppm"):
        say("preview: pdftoppm not installed (poppler-utils); open the PDF instead")
        return None
    cmd = ["pdftoppm", "-r", str(dpi), "-png"]
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    subprocess.run(cmd + [str(pdf), str(outdir / "page")], check=True)
    pngs = sorted(outdir.glob("page-*.png"))
    say(f"preview: {len(pngs)} page images in {outdir}")
    try:
        from PIL import Image
    except ImportError:
        say("preview: Pillow not installed, so no contact sheet; read the page images")
        return outdir
    for old in outdir.glob("contact-*.png"):
        old.unlink()
    per, cols = 12, 4
    for s in range(0, len(pngs), per):
        ims = [Image.open(p) for p in pngs[s:s + per]]
        w = max(i.width for i in ims)
        h = max(i.height for i in ims)
        rows = (len(ims) + cols - 1) // cols
        gap = 8
        sheet = Image.new("RGB", (cols * w + (cols + 1) * gap, rows * h + (rows + 1) * gap), (120, 120, 120))
        for k, im in enumerate(ims):
            r, c = divmod(k, cols)
            sheet.paste(im, (gap + c * (w + gap), gap + r * (h + gap)))
        name = outdir / f"contact-{s // per + 1}.png"
        sheet.save(name)
        say(f"preview: contact sheet {name} (pages {s + 1} to {s + len(ims)})")
    return outdir


# --------------------------------------------------------------------------- commands

def resolve_opts(args, meta: dict) -> dict:
    def pick(name, key=None):
        v = getattr(args, name.replace("-", "_"), None)
        if v is not None:
            return v
        return meta.get(key or name)

    theme = pick("theme") or "brief"
    if theme not in themes():
        raise BuildError(f"unknown theme '{theme}'. Themes: {', '.join(themes())}")
    o = {
        "theme": theme,
        "title": pick("title"), "subtitle": pick("subtitle"), "author": pick("author"),
        "date": pick("date"), "label": pick("label"), "header": pick("header"),
        "footer": pick("footer"), "to": meta.get("to"), "from": meta.get("from"),
        "cc": meta.get("cc"), "re": meta.get("re") or meta.get("subject"), "lang": meta.get("lang"),
        "css": args.css or [],
    }
    if o["date"] and str(o["date"]).lower() == "today":
        o["date"] = _dt.date.today().isoformat()
    paper = (pick("paper") or "").lower() or None
    if paper and paper not in PAPER:
        raise BuildError(f"unknown paper '{paper}'. Use: {', '.join(PAPER)}")
    o["paper"] = paper

    theme_defaults = {"reading": {"cover": True, "toc": True, "break": "h1"},
                      "dense": {"mark_sources": True}}.get(theme, {})

    def flag(name, default=False):
        v = getattr(args, name.replace("-", "_"), None)
        if v is not None:
            return v
        if name in meta:
            return truthy(meta[name])
        return theme_defaults.get(name.replace("-", "_"), default)

    o["cover"] = flag("cover")
    o["toc"] = flag("toc")
    o["endnotes"] = flag("endnotes")
    o["justify"] = flag("justify")
    o["mark_sources"] = flag("mark-sources")
    o["standfirst"] = not args.no_standfirst
    o["break"] = args.break_ or meta.get("break") or theme_defaults.get("break")
    if o["break"] and o["break"] not in ("h1", "h2", "none"):
        raise BuildError("--break takes h1, h2 or none")
    bs = pick("base-size")
    o["base_size"] = float(bs) if bs else None
    mp = pick("max-pages")
    o["max_pages"] = int(mp) if mp else None
    return o


def cmd_build(args) -> int:
    src = Path(args.src)
    if not src.is_file():
        raise BuildError(f"no such file: {src}")
    raw = src.read_text(encoding="utf-8")
    is_html = src.suffix.lower() in (".html", ".htm")
    meta, body_text = ({}, raw) if is_html else split_front_matter(raw)
    opts = resolve_opts(args, meta)
    if opts["theme"] == "none" and not is_html:
        raise BuildError("theme none is for HTML that carries its own stylesheet; "
                         "for Markdown pick brief, dense or reading")

    if args.no_em_dash and EM_DASH in body_text:
        n = body_text.count(EM_DASH)
        say(f"REFUSED: {n} em dash(es) in {src.name}. Split or re-punctuate these, then rebuild:")
        for i, ln in enumerate(body_text.split("\n"), 1):
            if EM_DASH in ln:
                say(f"  line {i}: {ln.strip()[:110]}")
        return EXIT_REFUSED

    out = Path(args.out) if args.out else src.with_suffix(".pdf")
    if out.resolve() == src.resolve():
        raise BuildError("output would overwrite the source")
    if out.exists() and not args.force:
        mine = made_by_mkpdf(out)
        if mine is False:
            raise BuildError(f"{out} exists and was not made by {GENERATOR}. Pass --out to write "
                             f"elsewhere, or --force to replace it.")

    if is_html:
        if opts["toc"] or opts["cover"]:
            say("  note: --toc and --cover apply to Markdown input; ignored for HTML")
        conv = None
        doc = build_html(src, meta, opts, None, raw)
    else:
        conv = md_to_html(body_text, opts)
        doc = build_html(src, meta, opts, conv, None)

    if args.html_out:
        Path(args.html_out).write_text(doc, encoding="utf-8")
        say(f"html   {args.html_out}")

    pages, warnings = render_pdf(doc, str(src.resolve().parent) + os.sep, out)
    extra = ""
    if conv and conv["notes"]["count"]:
        extra = f", {conv['notes']['count']} {'page footnotes' if conv['notes']['mode'] == 'page' else 'endnotes'}"
        if conv["notes"]["repeated"]:
            extra += f", {conv['notes']['repeated']} repeat reference(s) print as 'See note N.'"
    say(f"wrote  {out}  [{opts['theme']}{', ' + opts['paper'] if opts['paper'] else ''}{extra}]")

    code = EXIT_OK
    if not args.no_check:
        code = check(out, None if is_html else body_text, opts["max_pages"], pages, warnings)
    elif opts["max_pages"] and pages > opts["max_pages"]:
        say(f"OVER  {pages} pages against a budget of {opts['max_pages']}")
        code = EXIT_BUDGET
    if args.preview:
        preview(out)
    return code


def cmd_check(args) -> int:
    pdf = Path(args.pdf)
    if not pdf.is_file():
        raise BuildError(f"no such file: {pdf}")
    source = None
    if args.source:
        _, source = split_front_matter(Path(args.source).read_text(encoding="utf-8"))
    return check(pdf, source, args.max_pages)


def cmd_preview(args) -> int:
    pdf = Path(args.pdf)
    if not pdf.is_file():
        raise BuildError(f"no such file: {pdf}")
    preview(pdf, Path(args.out) if args.out else None, args.dpi, args.first, args.last)
    return EXIT_OK


def cmd_themes(args) -> int:
    for name, (path, desc) in themes().items():
        say(f"{name:9s} {desc}")
    return EXIT_OK


def cmd_doctor(args) -> int:
    osname = platform.system()
    ok = True

    def row(name, good, detail, hint=""):
        say(f"  [{'ok' if good else '--'}] {name:18s} {detail}")
        if not good and hint:
            say(f"       fix: {hint}")

    say(f"mkpdf doctor  ({osname}, Python {platform.python_version()}, {sys.executable})")
    row("python >= 3.9", sys.version_info >= (3, 9), platform.python_version(), "install Python 3.9 or newer")
    ok &= sys.version_info >= (3, 9)

    if osname == "Darwin":
        wp_hint = ("brew install pango, then install the Python packages in a private environment "
                   "(commands printed below); Homebrew Python refuses pip install --user")
    elif osname == "Windows":
        wp_hint = ("easiest: use WSL (Ubuntu) and follow the Linux steps. Native Windows needs "
                   "MSYS2 with Pango; see https://doc.courtbouillon.org/weasyprint/stable/first_steps.html")
    else:
        wp_hint = (f"{pip_cmd('weasyprint')}   (needs Pango 1.44+: Fedora "
                   f"'sudo dnf install pango', Debian/Ubuntu 'sudo apt install libpango-1.0-0 "
                   f"libpangoft2-1.0-0'; or the distro package python3-weasyprint)")
    try:
        import weasyprint
        v = weasyprint.__version__
        good = int(v.split(".")[0]) >= 54
        row("weasyprint >= 54", good, v, "upgrade: " + wp_hint)
        ok &= good
    except (ImportError, OSError) as e:
        row("weasyprint >= 54", False, f"not usable: {str(e)[:80]}", wp_hint)
        ok = False

    for mod, pipn in (("markdown_it", "markdown-it-py"), ("mdit_py_plugins", "mdit-py-plugins")):
        try:
            m = __import__(mod)
            row(pipn, True, getattr(m, "__version__", "ok"))
        except ImportError:
            row(pipn, False, "missing", pip_cmd(pipn))
            ok = False

    if osname == "Darwin":
        pop = "brew install poppler"
    elif osname == "Windows":
        pop = "use WSL, or: pip install pypdf (text and page checks only)"
    else:
        pop = "sudo dnf install poppler-utils  |  sudo apt install poppler-utils"
    for tool, use in (("pdftotext", "leak and word checks"), ("pdfinfo", "page count"),
                      ("pdffonts", "font check"), ("pdftoppm", "previews")):
        row(tool, bool(shutil.which(tool)), f"optional, for {use}", pop)
    for mod, pipn, use in (("PIL", "Pillow", "contact sheets"), ("pypdf", "pypdf", "checks without poppler")):
        try:
            __import__(mod)
            row(pipn, True, f"optional, for {use}")
        except ImportError:
            row(pipn, False, f"optional, for {use}", pip_cmd(pipn))

    fonts = sorted(p.name for p in FONTS_DIR.glob("*.ttf"))
    row("bundled fonts", len(fonts) >= 11, f"{len(fonts)} files in {FONTS_DIR}", "re-copy the skill's fonts/ folder")
    ok &= len(fonts) >= 11
    vp = venv_python()
    if vp:
        say(f"  note: private environment found at {vp}; build uses it when this Python lacks the packages")
    if ok:
        say("ready")
    else:
        say("not ready: fix the required rows marked --")
        say("  If pip refuses with 'externally-managed-environment' (recent Ubuntu, Homebrew Python),")
        say("  put the packages in a private environment instead; build and selftest find it automatically:")
        if osname == "Windows":
            say("    py -m venv %USERPROFILE%\\.venvs\\mkpdf")
            say("    %USERPROFILE%\\.venvs\\mkpdf\\Scripts\\pip install weasyprint markdown-it-py mdit-py-plugins")
        else:
            say("    python3 -m venv ~/.venvs/mkpdf")
            say("    ~/.venvs/mkpdf/bin/pip install weasyprint markdown-it-py mdit-py-plugins")
        say(f"  (or point {VENV_ENV} at any Python that has them)")
    return EXIT_OK if ok else EXIT_DEPS


def cmd_selftest(args) -> int:
    """Build the sample in every theme and prove the features, not just the exit code."""
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="mkpdf-selftest-"))
    say(f"selftest in {tmp}")
    for name in [t for t in themes() if t != "none"]:
        out = tmp / f"sample-{name}.pdf"
        ns = build_parser().parse_args(["build", str(SAMPLE), "--out", str(out), "--theme", name, "--toc"])
        code = cmd_build(ns)
        if code != EXIT_OK:
            failures.append(f"{name}: build/check exit {code}")
            continue
        text = pdf_text(out)
        if text is None:
            failures.append(f"{name}: cannot extract text to verify (install poppler-utils or pypdf)")
            continue
        # A page footnote must print on the SAME page as the sentence that cites it.
        pages_txt = [" ".join(p.split()) for p in text.split("\f")]
        ref = [i for i, p in enumerate(pages_txt) if "a claim that needs its source" in p]
        note = [i for i, p in enumerate(pages_txt) if "The footnote text lands at the foot of the page" in p]
        if not ref or not note:
            failures.append(f"{name}: footnote reference or text missing")
        elif ref[0] != note[0]:
            failures.append(f"{name}: footnote printed on page {note[0] + 1}, cited on page {ref[0] + 1}")
        if not re.search(r"Where the numbers came from\s*\.{3,}\s*\d", text):
            failures.append(f"{name}: contents page numbers missing")
        # Leaks are already caught by the build's own check (exit 4 above); the sample's
        # code block legitimately holds **kwargs, which is the case that check subtracts.
    # Refusal path.
    say("\n-- negative tests: the refusal, OVER and FAIL lines below are expected --")
    ns = build_parser().parse_args(["build", str(SAMPLE), "--out", str(tmp / "x.pdf"), "--no-em-dash"])
    em = tmp / "em.md"
    em.write_text("# T\n\nA sentence " + EM_DASH + " with a dash.\n", encoding="utf-8")
    ns.src = str(em)
    if cmd_build(ns) != EXIT_REFUSED:
        failures.append("--no-em-dash did not refuse")
    # Budget path.
    ns = build_parser().parse_args(["build", str(SAMPLE), "--out", str(tmp / "b.pdf"), "--max-pages", "1"])
    if cmd_build(ns) != EXIT_BUDGET:
        failures.append("--max-pages 1 did not report over budget")
    # A planted leak must fail the check.
    leak = tmp / "leak.md"
    leak.write_text("# Leak\n\nThis **bold never closes.\n\nA ref[^missing] with no note.\n", encoding="utf-8")
    ns = build_parser().parse_args(["build", str(leak), "--out", str(tmp / "leak.pdf")])
    if cmd_build(ns) != EXIT_CHECK:
        failures.append("planted Markdown leak was not caught")
    try:
        ns = build_parser().parse_args(["build", str(SAMPLE), "--out", str(tmp / "n.pdf"), "--theme", "none"])
        cmd_build(ns)
        failures.append("theme none accepted Markdown input")
    except BuildError:
        pass

    # HTML route. A document's own classes must not collide with the builder's: a register
    # with its own .cover and .src once risked a forced page break and unwrappable lines.
    say("\n-- HTML route --")
    long = "A long source line that must be free to wrap across the width of the page. " * 6
    own = tmp / "own.html"
    own.write_text("<!doctype html><html><head><title>Own classes</title><style>"
                   ".cover { border-bottom: 1px solid #000 } .src { color: #333 }</style></head><body>"
                   f"<div class='cover'><h1>Register</h1></div><p class='src'>{long}</p>"
                   "<p>Body text.</p></body></html>", encoding="utf-8")
    ns = build_parser().parse_args(["build", str(own), "--out", str(tmp / "own.pdf"), "--theme", "brief"])
    if cmd_build(ns) != EXIT_OK:
        failures.append("HTML route: build or check failed")
    else:
        t = " ".join((pdf_text(tmp / "own.pdf") or "").split())
        if pdf_pages(tmp / "own.pdf") != 1:
            failures.append("HTML route: the document's .cover inherited a page break")
        # Under the old class names this paragraph inherited nowrap and four of its six
        # sentences ran off the page edge: gone from the PDF, with no error.
        if t and t.count("width of the page") != 6:
            failures.append("HTML route: the document's .src inherited nowrap and lost text")
    # Theme none keeps the document's own design exactly and still offers the bundled fonts.
    bare = tmp / "bare.html"
    bare.write_text("<!doctype html><html><head><title>Bare</title><style>@page { size: A5; "
                    "@bottom-center { content: 'OWNFOOTER ' counter(page) } } "
                    "body { font-family: 'MK Serif' }</style></head><body><p>Only its own CSS.</p>"
                    "</body></html>", encoding="utf-8")
    ns = build_parser().parse_args(["build", str(bare), "--out", str(tmp / "bare.pdf"), "--theme", "none"])
    if cmd_build(ns) != EXIT_OK:
        failures.append("theme none: build or check failed")
    else:
        t = " ".join((pdf_text(tmp / "bare.pdf") or "").split())
        if "OWNFOOTER 1" not in t or "1 of 1" in t or "Bare" in t:
            failures.append("theme none: page furniture was added or the document's own was lost")
        fonts = pdf_fonts(tmp / "bare.pdf")
        if fonts is not None and not any(n.startswith("MK-Serif") for n, _ in fonts):
            failures.append("theme none: the bundled fonts were not available to the document")
    say("")
    if failures:
        say("SELFTEST FAILED")
        for f in failures:
            say(f"  - {f}")
        return EXIT_CHECK
    n = len([t for t in themes() if t != "none"])
    say(f"SELFTEST PASSED ({n} themes plus none; refusal, budget, leak and HTML-route paths)")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mkpdf.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="render Markdown or HTML to PDF, then check it")
    b.add_argument("src")
    b.add_argument("-o", "--out", help="output PDF (default: next to the source)")
    b.add_argument("--theme", help="brief (default), dense, reading; see: mkpdf.py themes")
    b.add_argument("--paper", help="letter, a4, legal, a5 (default: the theme's)")
    b.add_argument("--title")
    b.add_argument("--subtitle")
    b.add_argument("--author")
    b.add_argument("--date", help="free text, or 'today'")
    b.add_argument("--label", help="small caps kicker above the title, e.g. INTERNAL or DRAFT")
    b.add_argument("--header", help="running text at the top of every page, e.g. CONFIDENTIAL")
    b.add_argument("--footer", help="running footer text (default: the title)")
    b.add_argument("--cover", action=argparse.BooleanOptionalAction, default=None, help="title page")
    b.add_argument("--toc", action=argparse.BooleanOptionalAction, default=None, help="contents page with page numbers")
    b.add_argument("--break", dest="break_", choices=["h1", "h2", "none"], help="start a new page at each h1 or h2")
    b.add_argument("--endnotes", action=argparse.BooleanOptionalAction, default=None,
                   help="collect footnotes at the end instead of the foot of each page")
    b.add_argument("--justify", action=argparse.BooleanOptionalAction, default=None, help="justified, hyphenated body text")
    b.add_argument("--mark-sources", action=argparse.BooleanOptionalAction, default=None,
                   help="style bracketed citations like [EV-12] or [17 U.S.C. 107] small and grey")
    b.add_argument("--base-size", type=float, help="body size in points; everything scales from it")
    b.add_argument("--max-pages", type=int, help="page budget; exit 3 when the PDF runs over")
    b.add_argument("--no-em-dash", action="store_true", help="refuse to build if the source has em dashes")
    b.add_argument("--no-standfirst", action="store_true", help="do not treat the paragraph under the title as a standfirst")
    b.add_argument("--css", action="append", help="extra stylesheet, applied last (repeatable)")
    b.add_argument("--html-out", help="also write the intermediate HTML here, for debugging")
    b.add_argument("--preview", action="store_true", help="write page images and a contact sheet after building")
    b.add_argument("--no-check", action="store_true", help="skip the post-build check")
    b.add_argument("--force", action="store_true", help="overwrite an output PDF this tool did not make")
    b.set_defaults(func=cmd_build)

    c = sub.add_parser("check", help="check an existing PDF")
    c.add_argument("pdf")
    c.add_argument("--source", help="the Markdown it was built from, to tell leaks from code examples")
    c.add_argument("--max-pages", type=int)
    c.set_defaults(func=cmd_check)

    v = sub.add_parser("preview", help="page images and a contact sheet")
    v.add_argument("pdf")
    v.add_argument("--out", help="directory (default: <pdf>.preview/)")
    v.add_argument("--dpi", type=int, default=50)
    v.add_argument("--first", type=int)
    v.add_argument("--last", type=int)
    v.set_defaults(func=cmd_preview)

    sub.add_parser("themes", help="list themes").set_defaults(func=cmd_themes)
    sub.add_parser("doctor", help="check dependencies").set_defaults(func=cmd_doctor)
    sub.add_parser("selftest", help="build the sample in every theme and verify it").set_defaults(func=cmd_selftest)
    return p


VENV_ENV = "MKPDF_PYTHON"


def venv_python() -> Path | None:
    """The interpreter of a private environment holding the dependencies, if one exists.

    Recent Debian/Ubuntu and Homebrew Pythons refuse `pip install --user` (PEP 668), so the
    dependencies often live in a virtual environment. Looking for it here means the command in
    the docs, `python3 scripts/mkpdf.py ...`, works either way.
    """
    cand = [os.environ.get(VENV_ENV)] if os.environ.get(VENV_ENV) else []
    home = Path.home() / ".venvs" / "mkpdf"
    cand += [str(home / "bin" / "python"), str(home / "Scripts" / "python.exe")]
    for c in cand:
        if c and Path(c).is_file():
            return Path(c)
    return None


def deps_importable() -> bool:
    try:
        import markdown_it  # noqa: F401
        import mdit_py_plugins  # noqa: F401
        import weasyprint  # noqa: F401
        return True
    except (ImportError, OSError):
        return False


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd in ("build", "selftest") and not deps_importable() and not os.environ.get("MKPDF_REEXEC"):
        py = venv_python()
        # Compare paths as given, not resolved: a venv's python is a symlink to the base
        # interpreter, so resolving makes two different environments look identical.
        if py and Path(sys.executable).absolute() != py.absolute():
            os.environ["MKPDF_REEXEC"] = "1"
            os.execv(str(py), [str(py), str(Path(__file__).resolve())] + (argv if argv is not None else sys.argv[1:]))
    try:
        return args.func(args)
    except BuildError as e:
        say(f"error: {e}")
        return e.code


if __name__ == "__main__":
    sys.exit(main())
