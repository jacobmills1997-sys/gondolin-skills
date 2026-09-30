#!/usr/bin/env python3
"""savestate: the mechanical half of saving and resuming work across sessions.

A save state is written by the model, because only the model knows what happened and why. But
several parts of it are facts a command can print more reliably than anyone can type them: the
time, the git state, which files changed since the last save, whether the previous save was kept.
And a finished save has failure modes a linter catches in a second: a template placeholder left
in, "tomorrow" with no date, a pasted token.

Commands:
  find [DIR]        list the save-state files here, newest first, and name the convention in use
  snapshot [DIR]    time, git state and files changed since the last save, ready to paste
  archive [FILE]    copy the current save to savestates/ before rewriting it; prints the path
  new [DIR]         start SAVESTATE.md from the template (refuses if one exists)
  check [FILE]      lint a save: placeholders, relative dates, secrets, size, missing essentials

Exit codes: 0 ok, 1 usage or file error, 4 check failed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "reference" / "template.md"
ARCHIVE_DIR = "savestates"
DEFAULT_NAME = "SAVESTATE.md"

NAME_PATTERNS = [
    re.compile(r"^save[_-]?state.*\.md$", re.I),
    re.compile(r"^resume\.md$", re.I),
    re.compile(r"^.*handoff.*\.md$", re.I),
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache",
             ".pytest_cache", ".cache", ARCHIVE_DIR, ".idea", ".vscode"}
LARGE_KB = 60


def say(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w")


def human(n: int) -> str:
    return f"{n / 1024:.0f} KB" if n >= 1024 else f"{n} B"


def age(ts: float) -> str:
    s = max(0, dt.datetime.now().timestamp() - ts)
    if s < 3600:
        return f"{s / 60:.0f} min ago"
    if s < 86400 * 2:
        return f"{s / 3600:.0f} h ago"
    return f"{s / 86400:.0f} days ago"


def save_files(d: Path) -> list[Path]:
    out = []
    for base in (d, d / ARCHIVE_DIR):
        if not base.is_dir():
            continue
        for p in base.iterdir():
            if p.is_file() and ".bak" not in p.name and any(r.match(p.name) for r in NAME_PATTERNS):
                out.append(p)
    return sorted(out, key=lambda p: p.stat().st_mtime, reverse=True)


# --------------------------------------------------------------------------- find

def cmd_find(args) -> int:
    d = Path(args.dir).resolve()
    files = save_files(d)
    if not files:
        say(f"no save state in {d}")
        say(f"start one with: savestate.py new {args.dir}")
        return 0
    say(f"save-state files in {d}, newest first:")
    for p in files:
        st = p.stat()
        flag = "  <- large: read the top section first" if st.st_size > LARGE_KB * 1024 else ""
        say(f"  {str(p.relative_to(d)):48s} {human(st.st_size):>7s}  {age(st.st_mtime)}{flag}")
    live = [p for p in files if p.parent == d]
    dated = [p for p in live if re.search(r"\d{4}-\d{2}-\d{2}", p.name)]
    if (d / "RESUME.md").exists():
        say("convention: RESUME.md is the entry point; read it first, then the save it names")
    elif len(dated) >= 2:
        say(f"convention: dated files; newest is {dated[0].name}. Write the next one as a new dated file")
    elif any(p.name == DEFAULT_NAME for p in live):
        n = len([p for p in files if p.parent.name == ARCHIVE_DIR])
        say(f"convention: one living {DEFAULT_NAME}" + (f", {n} archived in {ARCHIVE_DIR}/" if n else ""))
    return 0


# --------------------------------------------------------------------------- snapshot

def git(d: Path, *a: str) -> str | None:
    if not shutil.which("git"):
        return None
    r = subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def cmd_snapshot(args) -> int:
    d = Path(args.dir).resolve()
    now = dt.datetime.now().astimezone()
    say(f"when:   {now.strftime('%Y-%m-%d %H:%M %Z')} (UTC {now.astimezone(dt.timezone.utc).strftime('%Y-%m-%d %H:%M')})")
    say(f"where:  {d}")

    top = git(d, "rev-parse", "--show-toplevel")
    if top:
        branch = git(d, "rev-parse", "--abbrev-ref", "HEAD") or "?"
        head = git(d, "log", "-1", "--format=%h %s") or "no commits"
        status = (git(d, "status", "--porcelain") or "").splitlines()
        changed = [s for s in status if not s.startswith("??")]
        untracked = [s for s in status if s.startswith("??")]
        ab = git(d, "rev-list", "--left-right", "--count", "@{upstream}...HEAD")
        sync = ""
        if ab:
            behind, ahead = ab.split()
            sync = f", {ahead} ahead / {behind} behind upstream"
        say(f"git:    {branch} @ {head}")
        say(f"        {len(changed)} changed, {len(untracked)} untracked{sync}"
            + ("" if top == str(d) else f" (repo root {top})"))
    else:
        say("git:    not a repository")

    prev = [p for p in save_files(d)]
    since = prev[0].stat().st_mtime if prev else (now.timestamp() - 86400)
    label = f"since the last save ({prev[0].name}, {age(since)})" if prev else "in the last 24 h (no earlier save)"
    recent = []
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        for f in files:
            p = Path(root) / f
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > since and not f.endswith((".pyc", ".swp")) and p not in prev:
                recent.append((m, p))
    recent.sort(reverse=True)
    say(f"files changed {label}: {len(recent)}")
    for m, p in recent[: args.limit]:
        say(f"  {dt.datetime.fromtimestamp(m).strftime('%m-%d %H:%M')}  {p.relative_to(d)}")
    if len(recent) > args.limit:
        say(f"  ... and {len(recent) - args.limit} more")
    return 0


# --------------------------------------------------------------------------- archive / new

def cmd_archive(args) -> int:
    f = Path(args.file)
    if not f.is_file():
        say(f"nothing to archive: {f} does not exist")
        return 0
    stamp = dt.datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d-%H%M")
    dest_dir = f.parent / ARCHIVE_DIR
    dest_dir.mkdir(exist_ok=True)
    dest = dest_dir / f"{f.stem}-{stamp}{f.suffix}"
    n = 2
    while dest.exists():
        dest = dest_dir / f"{f.stem}-{stamp}-{n}{f.suffix}"
        n += 1
    shutil.copy2(f, dest)
    say(f"archived {f.name} -> {dest.relative_to(f.parent)}")
    say(f"link it in the new save as: Previous save: {dest.relative_to(f.parent)}")
    return 0


def cmd_new(args) -> int:
    d = Path(args.dir).resolve()
    target = d / DEFAULT_NAME
    if target.exists():
        say(f"{target} exists. Archive it first (savestate.py archive), then rewrite it.")
        return 1
    text = TEMPLATE.read_text(encoding="utf-8")
    # Keep only the template itself: the explanatory preamble above the first heading goes.
    text = text[text.index("# Save state"):]
    now = dt.datetime.now().astimezone()
    text = (text.replace("{{project}}", d.name)
                .replace("{{YYYY-MM-DD HH:MM timezone}}", now.strftime("%Y-%m-%d %H:%M %Z"))
                .replace("{{YYYY-MM-DD}}", now.strftime("%Y-%m-%d")))
    target.write_text(text, encoding="utf-8")
    say(f"wrote {target}. Fill every {{{{...}}}} placeholder, delete sections that do not apply, "
        f"then run: savestate.py check {target}")
    return 0


# --------------------------------------------------------------------------- check

RELATIVE = re.compile(
    r"\b(today|tomorrow|yesterday|tonight|this (?:morning|afternoon|evening|week|month)|"
    r"last (?:night|week|month)|next (?:week|month)|in \d+ days|\d+ days ago)\b", re.I)
ABSOLUTE_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
SECRETS = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("API key (sk-...)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("password or secret assignment",
     re.compile(r"\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*[\"']?[^\s\"'`]{6,}", re.I)),
]
PLACEHOLDER = re.compile(r"\{\{[^{}\n]{1,120}\}\}")


def cmd_check(args) -> int:
    f = Path(args.file)
    if not f.is_file():
        say(f"no such file: {f}")
        return 1
    text = f.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    fails, warns = [], []

    in_code = False
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith("```"):
            in_code = not in_code
        for m in PLACEHOLDER.finditer(ln):
            fails.append(f"line {i}: template placeholder left in: {m.group(0)[:60]}")
        for name, pat in SECRETS:
            if pat.search(ln):
                fails.append(f"line {i}: possible secret ({name}). Point to where it is stored instead")
        # Quoted words are the user's, verbatim, and stay as said; only the save's own prose counts.
        own = re.sub(r'"[^"\n]*"|“[^”\n]*”', "", ln)
        rel = RELATIVE.search(own)
        if not in_code and rel and not ABSOLUTE_DATE.search(ln) and not ln.lstrip().startswith(">"):
            warns.append(f"line {i}: relative date '{rel.group(0)}' with no absolute "
                         f"date on the line; the reader will not know which day it meant")

    if not ABSOLUTE_DATE.search("\n".join(lines[:15])):
        warns.append("no absolute date (YYYY-MM-DD) in the first 15 lines; say when this was written")
    if not re.search(r"status", "\n".join(lines[:30]), re.I):
        warns.append("no status line near the top; the first thing a reader needs is where things stand")
    if not re.search(r"^#+ .*next", text, re.I | re.M):
        warns.append("no 'Next' section; a save without next actions makes the reader re-derive them")
    size = f.stat().st_size
    if size > LARGE_KB * 1024:
        warns.append(f"{human(size)}: too long to read in one pass at the start of a session. Move "
                     f"older sessions to {ARCHIVE_DIR}/ (savestate.py archive) and keep the live file "
                     f"to the current state plus the latest session")

    say(f"check {f.name}: {len(lines)} lines, {human(size)}")
    for x in fails:
        say(f"  FAIL  {x}")
    for x in warns[: args.max_warnings]:
        say(f"  WARN  {x}")
    if len(warns) > args.max_warnings:
        say(f"  ... {len(warns) - args.max_warnings} more warnings")
    if not fails and not warns:
        say("  ok")
    return 4 if fails else 0


# --------------------------------------------------------------------------- main

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="savestate.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("find", help="list save-state files and the convention in use")
    a.add_argument("dir", nargs="?", default=".")
    a.set_defaults(func=cmd_find)
    a = sub.add_parser("snapshot", help="time, git state, files changed since the last save")
    a.add_argument("dir", nargs="?", default=".")
    a.add_argument("--limit", type=int, default=40)
    a.set_defaults(func=cmd_snapshot)
    a = sub.add_parser("archive", help="copy the current save to savestates/ before rewriting it")
    a.add_argument("file", nargs="?", default=DEFAULT_NAME)
    a.set_defaults(func=cmd_archive)
    a = sub.add_parser("new", help="start SAVESTATE.md from the template")
    a.add_argument("dir", nargs="?", default=".")
    a.set_defaults(func=cmd_new)
    a = sub.add_parser("check", help="lint a save state")
    a.add_argument("file", nargs="?", default=DEFAULT_NAME)
    a.add_argument("--max-warnings", type=int, default=25)
    a.set_defaults(func=cmd_check)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
