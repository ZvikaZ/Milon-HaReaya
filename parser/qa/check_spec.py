"""Compare a run's per-paragraph types (output/debug_fix.txt) with the spec.

The spec is output.golden.check/debug_fix.txt: the expected final types (after analyze_and_fix) for
input_dict/dict_check.docx, a collection of the parser's bug cases gathered over the years.

    uv run src/main.py --pdf --file dict_check.docx     # writes output/debug_fix.txt
    .venv/Scripts/python.exe qa/check_spec.py [golden] [current] [--strict]

Paragraphs are compared after normalization: adjacent items of the same type are merged, whitespace
is collapsed, whitespace-only items and new_line items are dropped. A difference is "printed" when the
two types print differently (font/size/weight of their TeX command in milon.tex), else "type-only"
(same look in the PDF, but e.g. source vs definition matters for the web). Exit code 1 on any
printed difference that ACCEPTED doesn't list; --strict also on type-only ones.
"""
import difflib
import hashlib
import re
import sys

sys.path.insert(0, "src")
import bidi  # noqa: E402
import texer  # noqa: E402

# what each TeX command looks like (input_tex/milon.tex): font, pt, bold
LOOK = {"ערך": "T11B", "צערך": "T11B", "משנה": "T10B", "הגדרהמודגשת": "T10B", "הגדרה": "T10", "מקור": "T9",
        "צמשנה": "T9B", "צהגדרהמודגשת": "T9B", "צהגדרה": "T9", "צמקור": "T8", "תערך": "M11B",
        "תמשנה": "M9B", "תהגדרהמודגשת": "M9B", "תהגדרה": "M9", "תמקור": "M8", "מעוין": "T10",
        "מודגשגדול": "T11B", "צצמשנה": "T8B", "צצמקור": "T7", "stamletter": "Stam"}

# printed differences checked and accepted: spec paragraph -> (the start of its text, the fingerprint of what it
# prints now, why). A paragraph that prints anything else than what was accepted fails again.
WORD_SHOWS = "a spec error: Word shows the phrase as it prints now (qa/word_render.py)"
RZIA = "a רצי\"ה headword (10B opening a line, 9pt text) prints as a headword, 11B: the Rav, 2/11/2025"
ACCEPTED = {
    8: ("זהירות הפנימית", "f9415fa0", WORD_SHOWS),
    10: ("ע' במדור מונחי קבלה", "9246d3af", WORD_SHOWS),
    14: ("אשא דעי למרחוק", "b9c4ba54", WORD_SHOWS),
    25: ("אמונה", "87e4afdc", RZIA),
    39: ("אז", "faa60d4b", RZIA),
    83: ("אור ד' המהוה", "ee72db92", WORD_SHOWS),
    119: ("השערה", "8984230f", WORD_SHOWS),
}

ITEM = re.compile(r"([A-Za-z_\-]*):(.*?)\.\n (?=[A-Za-z_\-]*:|\Z)", re.S)
SEP = "---------------\n"


def look(t):
    if t in ("footnote", "footnote_recurrence", "FootnoteReference") or "heading" in t or not t:
        return t
    return LOOK.get(texer.LatexProcessor.latex_type(None, t), "?" + t)


def normalize(items, key=lambda t: t):
    out = []
    for t, x in items:
        t = key(t)
        x = re.sub(r"\s+", " ", bidi.strip(x))  # (the order of the print: qa/text_oracle.py)
        if t == "new_line" or not x.strip():
            continue
        if out and out[-1][0] == t:
            out[-1] = (t, out[-1][1] + x)
        else:
            out.append((t, x))
    return [(t, x.strip()) for t, x in out]


def load(path):
    text = open(path, encoding="utf-8").read()
    paras = []
    for block in text.split(SEP)[1:]:
        if not block.endswith(" "):
            block += " "
        paras.append(normalize([(t, x) for t, x in ITEM.findall(block) if t != "new_line"]))
    return paras


def show(para):
    return " | ".join(f"{t}:{x[:40]}" for t, x in para)


def fingerprint(para):
    return hashlib.sha1(repr(para).encode("utf-8")).hexdigest()[:8]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    strict = "--strict" in sys.argv
    golden = args[0] if args else "output.golden.check/debug_fix.txt"
    current = args[1] if len(args) > 1 else "output/debug_fix.txt"
    a, b = load(golden), load(current)
    # align paragraphs by their text, so an extra/missing paragraph doesn't shift everything
    key = lambda p: "".join(x for _, x in p).replace(" ", "")  # noqa: E731
    sm = difflib.SequenceMatcher(None, [key(p) for p in a], [key(p) for p in b], autojunk=False)
    printed = type_only = accepted = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                if a[i] == b[j]:
                    continue
                la, lb = normalize(a[i], look), normalize(b[j], look)
                if la != lb:
                    ok = ACCEPTED.get(i)
                    if ok and a[i][0][1].startswith(ok[0]) and fingerprint(lb) == ok[1]:
                        accepted += 1
                        print(f"\n#{i} accepted: {a[i][0][1][:30]}: {ok[2]}")
                        continue
                    printed += 1
                    d = next((n for n, (x, y) in enumerate(zip(la, lb)) if x != y), min(len(la), len(lb)))
                    d = max(d - 1, 0)  # one item of context before the first difference
                    print(f"\n#{i} PRINTED differently [{fingerprint(lb)}]: {a[i][0][1][:30]}")
                    print(f"  look spec: {show(la[d:d + 4])}\n  look now:  {show(lb[d:d + 4])}")
                else:
                    type_only += 1
                    if strict:
                        print(f"\n#{i} types differ (same print)\n  spec: {show(a[i])}\n  now:  {show(b[j])}")
        else:
            printed += max(i2 - i1, j2 - j1)
            for i in range(i1, i2):
                print(f"\n#{i} spec only ({op}): {show(a[i])}")
            for j in range(j1, j2):
                print(f"   now only ({op}): {show(b[j])}")
    print(f"\n{len(a)} spec paragraphs, {len(b)} now; {printed} print differently, {accepted} accepted, "
          f"{type_only} differ in type only")
    sys.exit(1 if printed or (strict and type_only) else 0)


if __name__ == "__main__":
    main()
