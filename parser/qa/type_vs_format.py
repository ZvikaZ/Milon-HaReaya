"""How well does a run's *effective* Word formatting predict the type the parser gives it?

Runs the real parser (parse.parse) unchanged, recording what analyze_and_fix gets and returns for every
paragraph, and lines that up with the runs' effective formatting (word_oracle.StyleResolver). Prints,
for every (font, size, bold, position-in-paragraph) the parser types its letters ended up with, before
and after analyze_and_fix.

    .venv/Scripts/python.exe qa/type_vs_format.py [--docx NAME] [--percent N] [--out FILE]

If each format maps to one type (up to the context rules analyze_and_fix already applies), a small
format -> type table can replace the classifier. It did (Nov 2026): formats.csv (format_classifier.py) replaced
the old styles.csv lookup and its fallback chain, removed 19/11/2026.
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402
import docx  # noqa: E402
import hyperlinks  # noqa: E402

from word_oracle import StyleResolver  # noqa: E402

HEB = re.compile(r"[א-ת]")
SKIP_ITEMS = ("footnote", "new_line")


def fmt_of(res, run, p):
    font = res.resolve(run, p, "font") or "?"
    font = "Miriam" if font == "Miriam" else ("Times" if font == "Times New Roman" else font)
    _, size, bold = res.format(run, p)
    return font, size, bold


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--out", default=None, help="write the full table here (default: stdout only)")
    args = ap.parse_args()

    calls = []
    orig = parse.analyze_and_fix

    def recorder(para):
        raw = list(para)
        fixed = orig(para)
        calls.append((raw, fixed))
        return fixed

    parse.analyze_and_fix = recorder
    os.makedirs("output", exist_ok=True)
    parse.parse(args.docx, args.percent)

    document = docx.Document(os.path.join("input_dict", args.docx))
    hyperlinks.unwrap_document(document)  # the runs as the parser reads them (hyperlinks' runs, page breaks as "\n")
    res = StyleResolver(document)
    paras = [p for p in document.paragraphs if p.text.strip()][:len(calls)]

    raw_tab = collections.defaultdict(collections.Counter)
    fix_tab = collections.defaultdict(collections.Counter)
    samples = collections.defaultdict(list)
    bad_runs = bad_chars = 0
    for p, (raw, fixed) in zip(paras, calls):
        items = [it for it in raw if it[0] != "footnote"][:-1]  # last item is the paragraph's new_line
        runs = p.runs
        if len(items) != len(runs):
            bad_runs += 1
            continue
        centered = p.alignment is not None and int(p.alignment) == 1
        chars = []  # (char, format key, raw type) per letter
        seen_letter = False
        fmts = [fmt_of(res, run, p) for run in runs]
        lettered = [k for k, (_, text) in enumerate(items) if HEB.search(text)]
        for k, (run, (rtype, text)) in enumerate(zip(runs, items)):
            f = fmts[k]
            pos = "start" if not seen_letter else "mid"
            if centered:
                pos = "centered-" + pos
            if f[2]:  # bold: what follows decides headword kinds; note the next differently-set run
                nxt = next((fmts[j] for j in lettered if j > k and fmts[j][1:] != f[1:]), None)
                pos += f" ->{nxt[1]:g}{'B' if nxt[2] else ''}" if nxt else " ->end"
            for ch in text.replace("@", ""):
                if HEB.match(ch):
                    chars.append((ch, f + (pos,), rtype))
                    seen_letter = True
            if "\n" in text:
                seen_letter = False
        out_chars = [(ch, t) for t, text in fixed if t not in SKIP_ITEMS for ch in text if HEB.match(ch)]
        if [c[0] for c in chars] != [c[0] for c in out_chars]:
            bad_chars += 1
            continue
        # count per word-ish unit: count letters, but key samples by first letter of each run of a type
        prev = None
        for (ch, key, rtype), (_, ftype) in zip(chars, out_chars):
            raw_tab[key][rtype] += 1
            fix_tab[key][ftype] += 1
            if (key, ftype) != prev and len(samples[(key, ftype)]) < 3:
                samples[(key, ftype)].append(p.text.strip()[:50])
            prev = (key, ftype)

    lines = [f"paragraphs: {len(calls)}, skipped: {bad_runs} run-count mismatch, {bad_chars} text mismatch",
             "counts are Hebrew letters", ""]
    for key in sorted(fix_tab, key=lambda k: -sum(fix_tab[k].values())):
        font, size, bold, pos = key
        total = sum(fix_tab[key].values())
        lines.append(f"{font} {size:g}{' B' if bold else ''} {pos}  ({total})")
        lines.append("   final: " + ", ".join(f"{t} {n}" for t, n in fix_tab[key].most_common(6)))
        lines.append("   raw:   " + ", ".join(f"{t} {n}" for t, n in raw_tab[key].most_common(6)))
        for t, _ in fix_tab[key].most_common(6)[1:4]:
            for s in samples[(key, t)][:1]:
                lines.append(f"      {t}: {s}")
    text = "\n".join(lines)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main()
