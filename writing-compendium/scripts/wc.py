#!/usr/bin/env python3
"""wc.py — build, check and scaffold a Research Compendium and Writing Guide.

    wc.py new   <DIR> --code XX --title "..."   scaffold a new compendium
    wc.py check <DIR>                            validate; exit 1 on error
    wc.py build <DIR> [--html-only]              render .html and .pdf
    wc.py bib   <DIR> [--html]                   paste-ready Sources block, house style

Single source of truth is <DIR>/compendium.yaml. The HTML is written here; the PDF is
rendered from that same HTML by the pdf-maker skill (theme `none`, so the compendium's own
stylesheet is the whole design), which also checks the result: page count, words per page,
Markdown that leaked through unrendered, missing images, fonts.
"""
import argparse, os, sys, re, datetime, subprocess, html as _html

try:
    import yaml
except ImportError:
    sys.exit("needs pyyaml:  pip install --user pyyaml")

ROMAN = ['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII','XIII','XIV','XV',
         'XVI','XVII','XVIII','XIX','XX','XXI','XXII','XXIII','XXIV','XXV','XXVI','XXVII']
GRADES = {'A','B','C'}
ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


# ---------------------------------------------------------------- load
def load(d):
    p = os.path.join(d, 'compendium.yaml')
    if not os.path.exists(p):
        sys.exit(f"no compendium.yaml in {d}")
    try:
        doc = yaml.safe_load(open(p)) or {}
    except yaml.YAMLError as e:
        # A traceback here tells you nothing useful; the mark does.
        sys.exit(f"compendium.yaml will not parse:\n{e}")
    for s in doc.get('sections', []):
        bf = s.get('body_file')
        if bf:
            fp = os.path.join(d, bf)
            s['body'] = open(fp).read() if os.path.exists(fp) else f"[MISSING BODY FILE {bf}]"
    return doc


def blocks_of(section):
    """Every content block in a section, whether at section level or inside a subsection.

    A section may be written in the legacy field grid (facts / quotes / notes / guards) or as
    an ordered list of blocks, or both. Blocks exist so a quote can be followed immediately by
    the paragraph that reads it, which is the move the exemplars make and the grid cannot.
    """
    out = list(section.get('blocks') or [])
    for sb in section.get('subs') or []:
        out.extend(sb.get('blocks') or [])
    return out


def quotes_of(section):
    """Every quote in a section, from the legacy `quotes` list and from blocks alike."""
    out = list(section.get('quotes') or [])
    for b in blocks_of(section):
        if isinstance(b, dict):
            if isinstance(b.get('quote'), dict):
                out.append(b['quote'])
            out.extend(b.get('quotes') or [])
    return out


def _strings_in(obj):
    """Every string anywhere inside a nested block, for citation scanning."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings_in(v)


def cites_in(section):
    """Every source number referenced anywhere in a section."""
    out = set()
    for q in quotes_of(section):
        if q.get('cite') is not None:
            out.add(int(q['cite']))
        for k in ('text', 'attribution'):
            out |= {int(n) for n in re.findall(r'\[(\d+)\]', str(q.get(k, '')))}
    for f in section.get('facts', []) or []:
        if isinstance(f, dict):
            if f.get('cite') is not None:
                out.add(int(f['cite']))
            out |= {int(n) for n in re.findall(r'\[(\d+)\]', str(f.get('text', '')))}
        elif isinstance(f, str):
            out |= {int(n) for n in re.findall(r'\[(\d+)\]', f)}
    for key in ('notes', 'angle', 'core_claim', 'safe_form', 'body'):
        v = section.get(key) or ''
        if isinstance(v, str):
            out |= {int(n) for n in re.findall(r'\[(\d+)\]', v)}
    for g in section.get('guards', []) or []:
        out |= {int(n) for n in re.findall(r'\[(\d+)\]', str(g))}
    for sb in section.get('subs') or []:
        out |= {int(n) for n in re.findall(r'\[(\d+)\]', str(sb.get('title', '')))}
    for b in blocks_of(section):
        for s in _strings_in(b):
            out |= {int(n) for n in re.findall(r'\[(\d+)\]', s)}
        if isinstance(b, dict):
            for f in b.get('facts') or []:
                if isinstance(f, dict) and f.get('cite') is not None:
                    out.add(int(f['cite']))
    return out


# ---------------------------------------------------------------- check
def check(d):
    doc = load(d)
    errs, warns = [], []
    meta = doc.get('meta', {})
    for k in ('code', 'title', 'version'):
        if not meta.get(k):
            errs.append(f"meta.{k} is missing")

    sources = doc.get('sources', []) or []
    nums = [s.get('n') for s in sources]
    if len(nums) != len(set(nums)):
        errs.append("duplicate source numbers in dossier")
    known = {int(n) for n in nums if n is not None}

    used = set()
    for s in doc.get('sections', []) or []:
        tag = f"section {s.get('num','?')} ({s.get('title','untitled')})"
        if not s.get('core_claim'):
            errs.append(f"{tag}: no core_claim")
        if not s.get('angle'):
            errs.append(f"{tag}: no angle (the bridge to drafting)")
        c = cites_in(s)
        used |= c
        for n in sorted(c - known):
            errs.append(f"{tag}: cites [{n}] which is not in the dossier")

        # A quote that nobody reads is inventory, not a writing aid. The exemplars follow every
        # block quote with the paragraph that says what it does; the field grid could not express
        # that, and a compendium built without it reads as a database.
        for where, blocks in ([(tag, s.get('blocks') or [])] +
                              [(f"{tag} / {sb.get('title','untitled')}", sb.get('blocks') or [])
                               for sb in (s.get('subs') or [])]):
            for i, b in enumerate(blocks):
                if not (isinstance(b, dict) and ('quote' in b or 'quotes' in b)):
                    continue
                nxt = blocks[i + 1] if i + 1 < len(blocks) else None
                if not (isinstance(nxt, dict) and
                        any(k in nxt for k in ('prose', 'callout', 'table'))):
                    q = b.get('quote') or (b.get('quotes') or [{}])[0]
                    warns.append(f"{where}: quote '{str(q.get('text',''))[:34]}...' is not "
                                 f"followed by prose reading it. A quote with no reading is "
                                 f"inventory, not a writing aid")
        for sb in s.get('subs') or []:
            t = str(sb.get('title', '')).strip().lower()
            if not t:
                errs.append(f"{tag}: a subsection has no title")
            elif t in ('key facts', 'facts', 'quotes', 'block quotes', 'analytical notes',
                       'notes', 'guards', 'table', 'reference table', 'sources'):
                warns.append(f"{tag}: subsection titled '{sb.get('title')}' names a container, "
                             f"not a move. Title it with the claim it makes")
        for f in [f for b in blocks_of(s) if isinstance(b, dict) for f in (b.get('facts') or [])]:
            if isinstance(f, dict) and f.get('grade') not in GRADES:
                errs.append(f"{tag}: fact '{str(f.get('text'))[:40]}...' has no valid grade")
        for q in quotes_of(s):
            head = (q.get('text') or '')[:40]
            if not q.get('attribution'):
                errs.append(f"{tag}: a quote has no attribution")
            if q.get('cite') is None:
                errs.append(f"{tag}: quote '{head}...' has no cite")
            if q.get('grade') not in GRADES:
                errs.append(f"{tag}: quote '{head}...' has no valid grade")
            if q.get('verified') is False:
                warns.append(f"{tag}: quote marked NOT verified against source")
            # The compendium is a writing tool: block quotes must carry MORE than the
            # suggested pull, so the writer can judge whether to extend or trim it.
            full, rec = str(q.get('text') or ''), q.get('recommend')
            if not rec:
                warns.append(f"{tag}: quote '{head}...' has no 'recommend' span, so nothing is "
                             f"marked as the suggested pull")
            else:
                if not any(find_pull(p, rec) for p in full.split('\n\n')):
                    errs.append(f"{tag}: quote '{head}...' has a 'recommend' span that does not "
                                f"appear in its 'text' (it must be a verbatim substring)")
                else:
                    nf, nr = len(_norm(full)), len(_norm(rec))
                    if nf < nr * 1.35 and nf - nr < 220:
                        warns.append(f"{tag}: quote '{head}...' gives too little context around "
                                     f"the pull ({nf} chars vs {nr} recommended). Extend the "
                                     f"passage; the writer needs to see what sits either side")
        for f in s.get('facts', []) or []:
            if isinstance(f, dict) and f.get('grade') not in GRADES:
                errs.append(f"{tag}: fact '{str(f.get('text'))[:40]}...' has no valid grade")
        # paste-ready fields are audience-facing: house rule bans em dashes there
        for k in ('safe_form', 'angle'):
            if '—' in (s.get(k) or ''):
                warns.append(f"{tag}: em dash in {k} (audience-facing field)")

    for n in sorted(known - used):
        src = next(s for s in sources if int(s['n']) == n)
        errs.append(f"source [{n}] {str(src.get('citation'))[:52]}... is NEVER CITED "
                    f"(the documented failure mode)")

    for s in sources:
        if s.get('article_facing'):
            if not s.get('url'):
                warns.append(f"source [{s.get('n')}] is article_facing but has no URL "
                             f"(the published Sources list shows a bare URL per entry)")
            if not s.get('short'):
                warns.append(f"source [{s.get('n')}] is article_facing but has no 'short' "
                             f"(house style is 'Title, Attribution, year', not a full citation)")
        if not s.get('note'):
            warns.append(f"source [{s.get('n')}]: no note on what it is FOR")
        if s.get('grade') not in GRADES:
            warns.append(f"source [{s.get('n')}]: no grade")

    struct = {str(x.get('id')) for x in (doc.get('article_structure') or [])}
    if struct:
        for s in doc.get('sections', []) or []:
            if s.get('supports') and str(s['supports']) not in struct:
                warns.append(f"section {s.get('num')}: supports '{s['supports']}' "
                             f"which is not in article_structure")

    print(f"{len(doc.get('sections',[]) or [])} sections, {len(sources)} sources, "
          f"{len(used)} cited")
    for w in warns:
        print(f"  WARN  {w}")
    for e in errs:
        print(f"  ERROR {e}")
    if not errs and not warns:
        print("  clean")
    return 1 if errs else 0


# ---------------------------------------------------------------- html
CSS = """
:root{--surface:#fcfcfb;--plane:#f4f3f0;--ink:#111;--ink2:#4a4945;--muted:#86847e;
--rule:#dcdad2;--quote:#2a5db0;--quoteBg:#eef3fb;--caveat:#c25a34;--caveatBg:#fdf1ea;
--shade:#f2f1ec;--gradeA:#1a7f37;--gradeB:#9a6700;--gradeC:#b3541e;
--pullBg:#fff3bf;--pullEdge:#e0b400}
@media print{:root{--plane:#fff}
@page{size:A4;margin:18mm 17mm 20mm;
@bottom-center{content:counter(page);font:9px "Noto Sans","DejaVu Sans","Liberation Sans",Arial,sans-serif;color:#86847e}}
@page:first{@bottom-center{content:none}}
.page{max-width:none;padding:0;background:#fff}
/* Sections start a fresh page. An earlier version of this stylesheet packed them to raise
   information-per-page; measured against the exemplars it ran 668 words per page against their
   373 to 438, and the author could not read it. Air is not decoration in a reference document,
   it is how the structure becomes visible. */
h2{break-before:page;break-after:avoid}
h2#s0{break-before:auto}
h3{break-after:avoid}
blockquote,table,.claim,.caveat,.angle,.src{break-inside:avoid}
blockquote+p{break-before:avoid}
.toc li{display:flex;align-items:baseline}
.toc li::after{content:target-counter(attr(data-h),page);font-variant-numeric:tabular-nums;
color:#86847e;padding-left:5px}
.toc li>a{order:0}.toc li>span.dots{flex:1;border-bottom:1px dotted #c9c7bf;margin:0 4px 3px}}
*{box-sizing:border-box}
body{margin:0;background:var(--plane);color:var(--ink);
font:15px/1.52 "Noto Sans","DejaVu Sans","Liberation Sans",Arial,sans-serif}
p{margin:0 0 13px;max-width:84ch}
.page{max-width:860px;margin:0 auto;background:var(--surface);padding:34px 40px 44px}
.cover{border-bottom:2px solid var(--ink);padding-bottom:20px;margin-bottom:26px}
.code{font-size:12px;letter-spacing:.2em;font-weight:700;color:var(--muted)}
h1{font-size:34px;line-height:1.08;margin:10px 0 6px;letter-spacing:-.02em;text-wrap:balance}
.sub{font-size:16px;color:var(--ink2);margin:0 0 12px}
.thesis{font-size:15px;font-style:italic;color:var(--ink2);border-left:3px solid var(--rule);
padding-left:14px;margin:16px 0;max-width:72ch;line-height:1.45}
.metaline{font-size:12px;color:var(--muted);margin-top:14px}
h2{font-size:23px;margin:38px 0 4px;padding-top:16px;border-top:2px solid var(--ink);
letter-spacing:-.01em;line-height:1.18}
h3{font-size:15.5px;font-weight:700;margin:30px 0 8px;color:var(--ink);line-height:1.3;
max-width:72ch}
.claim{background:var(--shade);border-left:3px solid var(--ink);padding:12px 16px;
margin:12px 0 22px;max-width:84ch}
.claim b{font-size:10px;letter-spacing:.11em;text-transform:uppercase;color:var(--muted);
display:block;margin-bottom:4px}
blockquote{margin:18px 0;padding:15px 20px;background:var(--quoteBg);
border-left:4px solid var(--quote);max-width:84ch}
blockquote p{margin:0 0 9px;line-height:1.45}
blockquote .attr{text-align:right;font-size:12.5px;color:var(--ink2);margin:8px 0 0;
text-wrap:balance;line-height:1.35}
/* The suggested pull is highlighted INSIDE a deliberately over-long passage, so the writer
   can see what sits either side and extend or trim it. */
mark.pull{background:var(--pullBg);box-shadow:inset 0 -1px 0 var(--pullEdge);
color:inherit;padding:0 1px}
.qlegend{font-size:11.5px;color:var(--muted);margin:0 0 10px;letter-spacing:.02em;
line-height:1.4}
/* Guards are frequent, so they are quiet by default. A wall of shouting boxes reads as noise
   and the reader stops seeing any of them. */
.caveat{margin:16px 0;padding:11px 15px 11px 14px;background:var(--caveatBg);
border-left:3px solid var(--caveat);font-size:14px;line-height:1.45;max-width:84ch}
.caveat b{font-size:10px;letter-spacing:.11em;text-transform:uppercase;color:var(--caveat);
display:block;margin-bottom:4px;font-weight:700}
.g{display:inline-block;font-size:10px;font-weight:700;padding:0 5px;border-radius:3px;
vertical-align:1px;margin-left:6px}
.gA{background:#e5f3e8;color:var(--gradeA)}.gB{background:#fdf3d8;color:var(--gradeB)}
.gC{background:#fbe9df;color:var(--gradeC)}
ul{padding-left:20px;margin:10px 0 14px;max-width:84ch}
li{margin:0 0 8px;line-height:1.45}
.angle{background:var(--shade);padding:12px 16px;margin:16px 0 0;font-size:14px;line-height:1.45;
max-width:84ch}
.angle b{font-size:10px;letter-spacing:.11em;text-transform:uppercase;color:var(--muted);
display:block;margin-bottom:4px}
.tcap{font-size:12.5px;color:var(--ink2);margin:16px 0 0;line-height:1.4;max-width:84ch}
table{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0 18px}
th,td{text-align:left;padding:8px 11px;border-bottom:1px solid var(--rule);vertical-align:top;
line-height:1.4}
th{background:var(--shade);font-size:10.5px;letter-spacing:.05em;text-transform:uppercase;
color:var(--muted);font-weight:600}
.toc a{color:var(--ink);text-decoration:none}
.toc li{margin:0;font-size:12.5px}
/* Two-level contents. Subsection titles are claim-shaped, so this page doubles as an outline
   of the argument rather than a list of containers. */
ul.toc.sub{padding-left:16px;margin:0 0 3px}
ul.toc.sub li{font-size:11.5px}
ul.toc.sub a{color:var(--ink2)}
.src{margin:0 0 7px;font-size:12.5px}
.src .cit{font-weight:600}
.src .u{font-size:11.5px;color:var(--quote);word-break:break-all}
.src .nt{color:var(--ink2);font-size:12.5px;margin-top:1px}
.held{font-size:10px;font-weight:700;color:var(--gradeA);background:#e5f3e8;
padding:0 4px;border-radius:3px;margin-left:5px}
.grp{font-size:11px;letter-spacing:.11em;text-transform:uppercase;color:var(--muted);
margin:13px 0 5px;padding-bottom:3px;border-bottom:1px solid var(--rule)}
"""


def gradetag(g):
    return f'<span class="g g{g}">{g}</span>' if g in GRADES else ''


def md_inline(s):
    s = _html.escape(str(s))
    # Emphasis may wrap a line break inside a YAML block, so it has to match across newlines.
    # Without re.S a wrapped **span** printed its asterisks into the TMDSA PDF. Italic may not
    # cross a blank line, so a stray asterisk cannot swallow the next paragraph.
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s, flags=re.S)
    s = re.sub(r'(?<!\w)\*((?:(?!\n\s*\n).)+?)\*(?!\w)', r'<i>\1</i>', s, flags=re.S)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    s = re.sub(r'\[(\d+)\]', r'<b>[\1]</b>', s)
    return s


def _norm(s):
    """Whitespace-insensitive form, so a YAML-folded 'recommend' still matches its passage."""
    return re.sub(r'\s+', ' ', str(s)).strip()


def find_pull(para, rec):
    """Locate `rec` inside `para` ignoring whitespace differences.

    Returns (start, end) character offsets into the ORIGINAL para, or None. Matching is
    whitespace-insensitive because compendium.yaml folds long strings, so the recommended
    span and the passage it came from rarely agree on line breaks.
    """
    if not rec:
        return None
    r = _norm(rec)
    if not r:
        return None
    # map each non-space char of para to its original index
    idx, flat = [], []
    prev_space = True
    for i, ch in enumerate(para):
        if ch.isspace():
            if not prev_space:
                flat.append(' '); idx.append(i)
            prev_space = True
        else:
            flat.append(ch); idx.append(i); prev_space = False
    hay = ''.join(flat).strip()
    off = 0
    while off < len(flat) and flat[off] == ' ':
        off += 1
    pos = hay.find(r)
    if pos < 0:
        return None
    a = idx[off + pos]
    b = idx[off + pos + len(r) - 1] + 1
    return (a, b)


def mark_pull(para, rec):
    """Render a passage with the suggested pull highlighted inside it."""
    span = find_pull(para, rec)
    if not span:
        return md_inline(para)
    a, b = span
    return (md_inline(para[:a]) + '<mark class="pull">' + md_inline(para[a:b]) + '</mark>'
            + md_inline(para[b:]))


QLEGEND = ('<p class="qlegend">Passages run longer than the suggested pull on purpose. '
           '<mark class="pull">Highlighted</mark> is the span suggested for the draft; '
           'the surrounding text is there so you can judge whether to extend or trim it.</p>')


def h_quote(P, q):
    P.append('<blockquote>')
    for para in str(q.get('text', '')).split('\n\n'):
        if para.strip():
            P.append(f'<p>{mark_pull(para.strip(), q.get("recommend"))}</p>')
    P.append(f'<p class="attr">— {md_inline(q.get("attribution",""))} '
             f'<b>[{q.get("cite")}]</b>{gradetag(q.get("grade"))}</p>')
    P.append('</blockquote>')


def h_table(P, t):
    if t.get('caption'):
        P.append(f'<p class="tcap">{md_inline(t["caption"])}</p>')
    P.append('<table><thead><tr>' +
             ''.join(f'<th>{_html.escape(str(h))}</th>' for h in t.get('header', [])) +
             '</tr></thead><tbody>')
    for row in t.get('rows', []):
        P.append('<tr>' + ''.join(f'<td>{md_inline(c)}</td>' for c in row) + '</tr>')
    P.append('</tbody></table>')


def h_facts(P, facts):
    P.append('<ul>')
    for f in facts:
        if isinstance(f, dict):
            P.append(f'<li>{md_inline(f.get("text",""))}{gradetag(f.get("grade"))}</li>')
        else:
            P.append(f'<li>{md_inline(f)}</li>')
    P.append('</ul>')


def h_blocks(P, blocks):
    """Render an author-ordered block list.

    The order is the point: a quote followed by the paragraph that reads it, a table where the
    argument needs one, a guard next to the claim it defends. The old fixed slot order made the
    reading paragraph impossible to place, which turned quotes into inventory.
    """
    for b in blocks or []:
        if isinstance(b, str):
            P.append(f'<p>{md_inline(b)}</p>')
            continue
        if not isinstance(b, dict):
            continue
        if 'prose' in b:
            for para in str(b['prose']).split('\n\n'):
                if para.strip():
                    P.append(f'<p>{md_inline(para.strip())}</p>')
        if 'quote' in b:
            h_quote(P, b['quote'])
        if 'quotes' in b:
            for q in b['quotes']:
                h_quote(P, q)
        if 'facts' in b:
            h_facts(P, b['facts'])
        if 'table' in b:
            h_table(P, b['table'])
        if 'callout' in b:
            c = b['callout']
            P.append(f'<div class="caveat"><b>{_html.escape(str(c.get("label","Note")))}</b>'
                     f'{md_inline(c.get("text",""))}</div>')
        if 'guard' in b:
            P.append(f'<div class="caveat"><b>The line that holds</b>{md_inline(b["guard"])}</div>')
        if 'guards' in b:
            for g in b['guards']:
                P.append(f'<div class="caveat"><b>The line that holds</b>{md_inline(g)}</div>')
        if 'safe_form' in b:
            P.append(f'<div class="caveat"><b>Paste-ready</b>{md_inline(b["safe_form"])}</div>')
        if 'claim' in b:
            P.append(f'<div class="claim">{md_inline(b["claim"])}</div>')
        if 'angle' in b:
            P.append(f'<div class="angle"><b>Article angle</b>{md_inline(b["angle"])}</div>')


def section_toc(s):
    """(letter, title, kind) for every lettered block in a section, in render order.

    One function drives both the table of contents and the body headings, so the two can never
    drift. Subsection titles are claim-shaped, which is what makes the contents page double as an
    outline of the argument, exactly as the exemplars' contents pages do.
    """
    items = [('Core claim', 'claim')]
    for sb in s.get('subs') or []:
        items.append((sb.get('title', ''), 'sub'))
    if s.get('facts'):
        items.append(('Key facts', 'facts'))
    if s.get('quotes'):
        items.append(('Primary-source block quotes', 'quotes'))
    if s.get('notes'):
        items.append(('Analytical notes', 'notes'))
    if s.get('guards'):
        items.append(('Guards', 'guards'))
    items.append(('Article angle', 'angle'))
    return [(ALPHA[i], t, k) for i, (t, k) in enumerate(items)]


def build_html(doc, out):
    m = doc.get('meta', {})
    P = []
    P.append('<meta charset="utf-8">')
    P.append(f'<title>{_html.escape(m.get("title","Compendium"))} — Research Compendium</title>')
    P.append(f'<style>{CSS}</style><div class="page">')
    P.append('<div class="cover">')
    P.append(f'<div class="code">{_html.escape(m.get("code",""))}</div>')
    P.append(f'<h1>{_html.escape(m.get("title",""))}</h1>')
    P.append(f'<p class="sub">{_html.escape(m.get("subtitle","A Research Compendium &amp; Writing Guide"))}</p>')
    if m.get('thesis'):
        P.append(f'<p class="thesis">{md_inline(m["thesis"])}</p>')
    bits = []
    if m.get('target_words'): bits.append(f'Target article length: {m["target_words"]}')
    if m.get('version'): bits.append(m['version'])
    bits.append(f'Compiled {m.get("compiled", datetime.date.today().isoformat())}')
    P.append(f'<p class="metaline">{" &middot; ".join(_html.escape(b) for b in bits)}</p>')
    P.append('</div>')

    if doc.get('article_structure'):
        P.append('<h2>Article structure this compendium supports</h2><ul>')
        for a in doc['article_structure']:
            P.append(f'<li><b>&sect;{_html.escape(str(a.get("id","")))}. '
                     f'{_html.escape(a.get("title",""))}</b> — {md_inline(a.get("summary",""))}</li>')
        P.append('</ul>')

    P.append('<h2>Contents</h2><ul class="toc">')
    for s in doc.get('sections', []) or []:
        n = s.get('num')
        P.append(f'<li data-h="#s{n}"><a href="#s{n}">'
                 f'{_html.escape(str(n))}. {_html.escape(s.get("title",""))}</a>'
                 f'<span class="dots"></span></li>')
        P.append('<ul class="toc sub">')
        for letter, title, _kind in section_toc(s):
            P.append(f'<li data-h="#s{n}-{letter}"><a href="#s{n}-{letter}">'
                     f'{_html.escape(str(n))}.{letter} &mdash; {_html.escape(str(title))}</a>'
                     f'<span class="dots"></span></li>')
        P.append('</ul>')
    P.append('<li data-h="#dossier"><a href="#dossier">Source Dossier</a>'
             '<span class="dots"></span></li></ul>')

    for s in doc.get('sections', []) or []:
        n = s.get('num')
        P.append(f'<h2 id="s{n}">{_html.escape(str(n))}. {_html.escape(s.get("title",""))}</h2>')
        labels = section_toc(s)
        pos = [0]

        def head(expect):
            letter, title, kind = labels[pos[0]]
            pos[0] += 1
            assert kind == expect, f"section {n}: heading order drifted at {letter}"
            P.append(f'<h3 id="s{n}-{letter}">{_html.escape(str(n))}.{letter} &mdash; '
                     f'{md_inline(str(title))}</h3>')

        head('claim')
        P.append(f'<div class="claim">{md_inline(s["core_claim"])}</div>')
        if s.get('body'):
            for para in [p for p in s['body'].split('\n\n') if p.strip()]:
                P.append(f'<p>{md_inline(para.strip())}</p>')
        if quotes_of(s):
            P.append(QLEGEND)
        if s.get('blocks'):
            h_blocks(P, s['blocks'])
        for sb in s.get('subs') or []:
            head('sub')
            if sb.get('claim'):
                P.append(f'<div class="claim">{md_inline(sb["claim"])}</div>')
            h_blocks(P, sb.get('blocks'))
        if s.get('facts'):
            head('facts')
            h_facts(P, s['facts'])
        if s.get('quotes'):
            head('quotes')
            for q in s['quotes']:
                h_quote(P, q)
        if s.get('notes'):
            head('notes')
            P.append(f'<p>{md_inline(s["notes"])}</p>')
        if s.get('table'):
            h_table(P, s['table'])
        if s.get('guards'):
            head('guards')
            for g in s['guards']:
                P.append(f'<div class="caveat"><b>The line that holds</b>{md_inline(g)}</div>')
        if s.get('safe_form'):
            P.append(f'<div class="caveat"><b>Paste-ready</b>{md_inline(s["safe_form"])}</div>')
        head('angle')
        P.append(f'<div class="angle">{md_inline(s["angle"])}</div>')

    P.append('<h2 id="dossier">Source Dossier — Annotated Bibliography</h2>')
    P.append('<p>Each entry gives the citation, a link where one exists, and a note on what the '
             'source provides and how to cite it.</p>')
    groups, order = {}, []
    for s in sorted(doc.get('sources', []) or [], key=lambda x: int(x.get('n', 0))):
        g = s.get('group', 'Sources')
        if g not in groups:
            groups[g] = []
            order.append(g)
        groups[g].append(s)
    for g in order:
        P.append(f'<div class="grp">{_html.escape(g)}</div>')
        for s in groups[g]:
            held = '<span class="held">HELD</span>' if s.get('held') else ''
            P.append(f'<div class="src"><span class="cit">[{s.get("n")}] '
                     f'{md_inline(s.get("citation",""))}</span>{held}{gradetag(s.get("grade"))}')
            if s.get('url'):
                P.append(f'<div class="u">{_html.escape(s["url"])}</div>')
            if s.get('note'):
                P.append(f'<div class="nt">{md_inline(s["note"])}</div>')
            P.append('</div>')
    P.append('</div>')
    open(out, 'w').write('\n'.join(P))
    return out


# ---------------------------------------------------------------- pdf
def mkpdf_path():
    """pdf-maker's builder: $MKPDF if set, else the sibling skill in the same skills folder."""
    env = os.environ.get('MKPDF')
    if env:
        return env
    here = os.path.dirname(os.path.realpath(__file__))
    return os.path.join(os.path.dirname(os.path.dirname(here)), 'pdf-maker', 'scripts', 'mkpdf.py')


def build_pdf(html_path, out):
    """Render the compendium's own HTML through pdf-maker and return its exit code.

    One renderer and one check for every PDF on the machine. `--theme none` adds nothing to
    the design; `--force` because this PDF is always regenerated from the YAML.
    """
    mk = mkpdf_path()
    if not os.path.exists(mk):
        print(f"  no PDF: the pdf-maker skill is not at {mk} (install it, or set MKPDF)")
        return 2
    sys.stdout.flush()  # keep this script's lines in order with the child's
    r = subprocess.run([sys.executable, mk, 'build', html_path, '--out', out,
                        '--theme', 'none', '--force'])
    return r.returncode


# ---------------------------------------------------------------- bibliography
def bib(d, html_out=False):
    """Emit a publication-ready Sources block in the Pragmatic Papers house style.

    Decoded from the live article "The Price of the Bleeding Edge" (pragmaticpapers.com):
      <h2>Sources</h2>
      <ol class="list-inside list-decimal font-serif">
        <li><span id="footnote-N">Title, Attribution, year</span><a href="URL">URL</a></li>
    Inline reference is a bracketed numeral with a SPACE before it, sitting BEFORE the
    sentence's terminal period:  ...they asphyxiated [3] .
    Numbering comes from list POSITION, so the article's Sources list is renumbered 1..n
    over only the sources actually cited in the piece. The compendium dossier is the
    working superset; this is the published subset.
    """
    src = [x for x in sorted(doc_sources(d), key=lambda x: int(x.get('n', 0)))
           if x.get('article_facing')]
    if not src:
        print("no sources marked article_facing: true")
        return 0
    if html_out:
        print('<h2>Sources</h2>')
        print('<ol class="list-inside list-decimal font-serif">')
        for i, x in enumerate(src, 1):
            u = (x.get('url') or '').strip()
            a = f'<a href="{u}" target="_blank" rel="noopener noreferrer">{u}</a>' if u else ''
            print(f'  <li><span id="footnote-{i}" class="mr-1">'
                  f'{x.get("short") or x.get("citation","")}</span>{a}</li>')
        print('</ol>')
    else:
        print('Sources\n')
        for i, x in enumerate(src, 1):
            print(f'{i}. {x.get("short") or x.get("citation","")}')
            if x.get('url'):
                print(f'   {x["url"].strip()}')
        print()
    print(f'# {len(src)} article-facing of {len(doc_sources(d))} in the dossier', file=sys.stderr)
    print('# inline form:  ...claim [N] .   (space before bracket, before the period)',
          file=sys.stderr)
    return 0


def doc_sources(d):
    return load(d).get('sources', []) or []


# ---------------------------------------------------------------- new
SKELETON = """meta:
  code: {code}
  title: {title}
  subtitle: A Research Compendium & Writing Guide
  thesis: >-
    One sentence. The claim the whole article exists to make.
  target_words: "2,000-3,000"
  version: V1
  compiled: {today}

article_structure:
  - id: "1"
    title: First section of the article
    summary: what it does

sections:
  - num: I
    title: First compendium section
    supports: "1"
    core_claim: One sentence.
    facts:
      - text: A supporting fact [1]
        grade: A
    quotes:
      # text = a DELIBERATELY OVER-LONG verbatim passage. Give the writer the whole
      # paragraph, or the sentences either side, not just the bit you would use.
      # recommend = the span you suggest pulling. Must be a verbatim substring of text.
      # It renders highlighted inside the full passage so the writer can extend or trim.
      - text: >-
          The sentence before, which sets up the point and may or may not be needed.
          The span you would actually use in the draft. The sentence after, which the
          writer may decide changes the meaning enough to include.
        recommend: The span you would actually use in the draft.
        attribution: Author, Work, page
        cite: 1
        grade: A
        verified: false
    notes: Where the interpretive leap from source to thesis sits.
    guards:
      - Write X, because Y. State the form that holds, not the form that is forbidden.
    safe_form: Paste-ready wording that survives audit.
    angle: How this gets used in the draft.

sources:
  - n: 1
    group: Primary sources
    citation: "Author. Title. Publisher, year."
    url: ""
    held: false
    grade: A
    note: What it provides and how to cite it.
"""


def new(d, code, title):
    os.makedirs(os.path.join(d, 'sections'), exist_ok=True)
    p = os.path.join(d, 'compendium.yaml')
    if os.path.exists(p):
        sys.exit(f"{p} already exists")
    open(p, 'w').write(SKELETON.format(code=code, title=title,
                                       today=datetime.date.today().isoformat()))
    print(f"scaffolded {p}")
    return 0


def build(d, html_only=False):
    doc = load(d)
    stem = os.path.join(d, (doc.get('meta', {}).get('code') or 'compendium') + '_Compendium')
    h = build_html(doc, stem + '.html')
    print("wrote", h)
    if html_only:
        return 0
    code = build_pdf(h, stem + '.pdf')
    if code == 2:
        print("  PDF not built: a dependency is missing. Run: "
              f"python3 {mkpdf_path()} doctor")
    elif code:
        print(f"  pdf-maker's check failed (exit {code}); the lines above say what to fix")
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('new'); a.add_argument('dir'); a.add_argument('--code', required=True)
    a.add_argument('--title', required=True)
    b = sub.add_parser('check'); b.add_argument('dir')
    c = sub.add_parser('build'); c.add_argument('dir'); c.add_argument('--html-only',
                                                                      action='store_true')
    e = sub.add_parser('bib'); e.add_argument('dir'); e.add_argument('--html', action='store_true')
    n = ap.parse_args()
    if n.cmd == 'new':
        return new(n.dir, n.code, n.title)
    if n.cmd == 'check':
        return check(n.dir)
    if n.cmd == 'bib':
        return bib(n.dir, n.html)
    return build(n.dir, n.html_only)


if __name__ == '__main__':
    sys.exit(main())
