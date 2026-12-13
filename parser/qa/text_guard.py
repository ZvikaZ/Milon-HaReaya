"""Finds the book's text in git-tracked files (the repo is public: the full text must never be committed).

    uv run python qa/text_guard.py [--debug debug.json] [--front debug_front.json]

Run from parser/. It reads the whole book's text from debug.json (and debug_front.json, the front matter, if it
exists), normalizes it (no vowel points or cantillation, no punctuation, no geresh/quote marks, lower case, single
spaces), hashes every run of 8 consecutive words into a set, and looks every file of `git ls-files` up against it.
Design: docs/site-tests.md, "A guard on book text".

Each item of a page, each footnote and each front-matter "skipped" string is its own text: a run of 8 words never
crosses from one item to the next. Simple, and good enough.

Order of the checks per tracked file: ALLOWED (samples of the book on purpose) -> ICON_IMAGES (images only) ->
other binary files (a finding) -> text files (read as UTF-8; undecodable or over 50 MB: skipped and listed;
otherwise every 8-word run is looked up; a hit is a finding).

Exit code: 0 clean, 1 any finding, 3 SKIP (no debug.json, or fewer than 200,000 words: a --percent or spec build).
The full output is also written to output/text_guard.txt (utf-8: the console may not show Hebrew).
Hidden option: --file PATH checks one extra file (also untracked), for testing the detection.
--commits RANGE (e.g. origin/pdf-revival..HEAD): instead of the tracked files, every version of every file that a
commit of RANGE adds or changes: a push publishes the whole history, and a text removed later stays in its commit.
Run it before every push.
"""
import argparse
import json
import os
import re
import subprocess
import sys

OUT = []

RUN = 8
MIN_WORDS = 200000
MAX_BYTES = 50 * 1024 * 1024

# Adding to this list is the user's decision, never a way to make the guard pass.
ALLOWED = [
    "parser/input_dict/dict_check.docx",
    "parser/input_dict/dict_short.docx",
    "parser/input_dict/rejects.docx",
    "parser/output.golden.check/",
    "parser/tex.golden.short/",
    "site/test/fixtures/",
    # public since 2024 (the old site's front matter and abbreviations, the old parser): allowed by the user,
    # 17/11/2026
    "TEMP/input_web/index.html",
    "TEMP/input_web/opening_",
    "frontend/src/utils/books-acronyms.tsx",
    "parser/src/OLD-main.py",
]

# app icons, splash screens and the icon design sheets: no book text (Claude's choice of 17/11/2026, for the user to confirm)
ICON_IMAGES = [
    "android/app/src/main/res/",
    "android/app/src/main/milon-playstore.png",
    "site/public/icon-",
    "design/icons/",
    "TEMP/input_web/res/",
]
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
BINARY_EXT = (".docx", ".doc", ".pdf", ".pkl", ".zip", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".xlsx", ".odt")

# normalization
_TABLE = {}
for _c in range(0x0591, 0x05C8):
    _TABLE[_c] = None
for _c in (0x05BE, 0x05C0, 0x05C3, 0x05C6):
    _TABLE[_c] = " "
for _c in (0x05F3, 0x05F4, ord('"'), ord("'")):
    _TABLE[_c] = None
_NONWORD = re.compile(r"[\W_]+")


def say(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("ascii", "backslashreplace").decode())


def words(text):
    return _NONWORD.sub(" ", text.translate(_TABLE).lower()).split()


def add_runs(ws, runs):
    for i in range(len(ws) - RUN + 1):
        runs.add(hash(" ".join(ws[i:i + RUN])))


def page_texts(pages):
    for p in pages:
        for it in p.get("items", []):
            if len(it) > 1 and isinstance(it[1], str):
                yield it[1]
        for fn in (p.get("footnotes") or {}).values():
            for c in fn.get("content", []):
                t = c.get("text")
                if isinstance(t, str):
                    yield t


def book_texts(debug, front):
    with open(debug, encoding="utf-8") as f:
        pages = json.load(f)
    yield from page_texts(pages)
    if front and os.path.exists(front):
        with open(front, encoding="utf-8") as f:
            d = json.load(f)
        yield from page_texts(d.get("pages", []))
        for s in d.get("skipped", []):
            if isinstance(s, str):
                yield s


def scan(ws, runs):
    """(number of hits, first hit's words or None)"""
    n, first = 0, None
    for i in range(len(ws) - RUN + 1):
        run = ws[i:i + RUN]
        if hash(" ".join(run)) in runs:
            n += 1
            if first is None:
                first = " ".join(run)
    return n, first


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug", default="debug.json")
    ap.add_argument("--front", default="debug_front.json")
    ap.add_argument("--file", help="check one extra file (testing)")
    ap.add_argument("--commits", help="every file version a commit of this range adds or changes (before a push)")
    args = ap.parse_args()
    parser_dir = os.getcwd()
    root = os.path.abspath(os.path.join(parser_dir, ".."))

    def finish(code):
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "text_guard.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(OUT) + "\n")
        sys.exit(code)

    if not os.path.exists(args.debug):
        say("SKIP: %s is missing (the guard needs the full book's parse)" % args.debug)
        finish(3)
    runs = set()
    nwords = 0
    for t in book_texts(args.debug, args.front):
        ws = words(t)
        nwords += len(ws)
        add_runs(ws, runs)
    say("book: %d words, %d distinct %d-word runs" % (nwords, len(runs), RUN))
    if nwords < MIN_WORDS:
        say("SKIP: %s holds only %d words (< %d): a --percent or spec build, not the full book"
            % (args.debug, nwords, MIN_WORDS))
        finish(3)

    def git(*a):
        return subprocess.run(["git", "-c", "core.quotepath=off", *a], cwd=root, capture_output=True, check=True).stdout

    def from_disk(full):
        if not os.path.isfile(full):
            return None
        if os.path.getsize(full) > MAX_BYTES:
            return b"\0BIG"
        with open(full, "rb") as f:
            return f.read()

    if args.commits:
        # (label, path, reader): each file version once (by its blob id)
        todo, seen = [], set()
        raw = git("log", "--format=%H", "--raw", "--no-abbrev", "--no-renames", "--diff-filter=AM", args.commits).decode("utf-8")
        commit = ""
        for line in raw.splitlines():
            if re.fullmatch(r"[0-9a-f]{40}", line):
                commit = line
            elif line.startswith(":"):
                meta, path = line.split("\t", 1)
                blob = meta.split()[3]
                if blob in seen:
                    continue
                seen.add(blob)
                todo.append(("%s (%s)" % (path, commit[:7]), path, lambda b=blob: git("cat-file", "blob", b)))
        tracked = todo
    else:
        out = git("ls-files", "-z")
        tracked = [p for p in out.decode("utf-8").split("\0") if p]
        todo = [(p, p, lambda f=os.path.join(root, p): from_disk(f)) for p in tracked]
    findings, skipped_dec, skipped_big = [], [], []
    n_allowed = n_icons = n_text = 0
    if args.file:
        todo.append((args.file, args.file, lambda f=args.file: from_disk(f)))
    for label, rel, read in todo:
        low = rel.lower()
        if rel != args.file or not args.file:
            if any(rel.startswith(a) for a in ALLOWED):
                n_allowed += 1
                continue
            if low.endswith(IMAGE_EXT) and any(rel.startswith(a) for a in ICON_IMAGES):
                n_icons += 1
                continue
        if low.endswith(BINARY_EXT):
            findings.append("%s: binary file (docx/pdf/pkl/zip/image...) on no allowed list" % label)
            continue
        raw = read()
        if raw is None:
            continue
        if raw == b"\0BIG" or len(raw) > MAX_BYTES:
            skipped_big.append(label)
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            skipped_dec.append(label)
            continue
        n_text += 1
        n, first = scan(words(text), runs)
        if n:
            findings.append("%s: %d hits; first: %s" % (label, n, first))

    say("%s: %d (allowed %d, icon images %d, text files read %d)"
        % ("file versions in " + args.commits if args.commits else "tracked files", len(tracked), n_allowed, n_icons, n_text))
    say("skipped, not UTF-8 (%d): %s" % (len(skipped_dec), ", ".join(skipped_dec)))
    say("skipped, over 50 MB (%d): %s" % (len(skipped_big), ", ".join(skipped_big)))
    if findings:
        say("FINDINGS (%d):" % len(findings))
        for f in findings:
            say("  " + f)
        finish(1)
    say("clean")
    finish(0)


if __name__ == "__main__":
    main()
