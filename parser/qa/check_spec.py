"""Compare a run's per-paragraph types (output/debug_fix.txt) with the spec.

The spec is output.golden.check/debug_fix.txt: the expected final types (after analyze_and_fix) for
input_dict/dict_check.docx, a collection of the parser's bug cases gathered over the years.

    uv run src/main.py --pdf --file dict_check.docx     # writes output/debug_fix.txt
    .venv/Scripts/python.exe qa/check_spec.py [golden] [current]

Paragraphs are compared after normalization: adjacent items of the same type are merged, whitespace
is collapsed, whitespace-only items and new_line items are dropped. Exit code 1 if any paragraph
differs.
"""
import difflib
import re
import sys

ITEM = re.compile(r"([A-Za-z_\-]*):(.*?)\.\n (?=[A-Za-z_\-]*:|\Z)", re.S)
SEP = "---------------\n"


def load(path):
    text = open(path, encoding="utf-8").read()
    paras = []
    for block in text.split(SEP)[1:]:
        items = [(t, x) for t, x in ITEM.findall(block.strip(" ") + (" " if not block.endswith(" ") else ""))]
        paras.append(normalize(items))
    return paras


def normalize(items):
    out = []
    for t, x in items:
        x = re.sub(r"\s+", " ", x)
        if t == "new_line" or not x.strip():
            continue
        if out and out[-1][0] == t:
            out[-1] = (t, out[-1][1] + x)
        else:
            out.append((t, x))
    return [(t, x.strip()) for t, x in out]


def show(para):
    return " | ".join(f"{t}:{x[:40]}" for t, x in para)


def main():
    golden = sys.argv[1] if len(sys.argv) > 1 else "output.golden.check/debug_fix.txt"
    current = sys.argv[2] if len(sys.argv) > 2 else "output/debug_fix.txt"
    a, b = load(golden), load(current)
    # align paragraphs by their text, so an extra/missing paragraph doesn't shift everything
    key = lambda p: "".join(x for _, x in p).replace(" ", "")
    sm = difflib.SequenceMatcher(None, [key(p) for p in a], [key(p) for p in b], autojunk=False)
    bad = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                if a[i] != b[j]:
                    bad += 1
                    print(f"\n#{i} types differ\n  spec: {show(a[i])}\n  now:  {show(b[j])}")
        else:
            bad += max(i2 - i1, j2 - j1)
            for i in range(i1, i2):
                print(f"\n#{i} spec only ({op}): {show(a[i])}")
            for j in range(j1, j2):
                print(f"   now only ({op}): {show(b[j])}")
    print(f"\n{len(a)} spec paragraphs, {len(b)} now; {bad} differ")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
