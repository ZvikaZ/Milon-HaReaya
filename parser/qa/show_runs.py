"""Print the runs of DOCX paragraphs with their effective format and raw size/rtl attributes.

    .venv/Scripts/python.exe qa/show_runs.py [--docx dict_check.docx] TEXT...   (paragraphs starting with TEXT)
"""
import argparse
import os
import sys

sys.path.insert(0, "src")
import parse  # noqa: E402,F401  (the parser's modules as it loads them; until 26/11/2026 it also put a 2015 python-docx on sys.path)
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402
import hyperlinks  # noqa: E402


def raw(run):
    rpr = run._r.rPr
    if rpr is None:
        return ""
    out = []
    for tag in ("sz", "szCs", "b", "bCs", "rtl", "cs", "vertAlign", "rStyle"):
        el = rpr.find(qn("w:" + tag))
        if el is not None:
            v = el.get(qn("w:val"))
            out.append(tag if v is None else f"{tag}={v}")
    return " ".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="dict_check.docx")
    ap.add_argument("starts", nargs="+")
    args = ap.parse_args()
    d = docx.Document(os.path.join("input_dict", args.docx))
    hyperlinks.unwrap_document(d)  # the runs as the parser reads them (hyperlinks' runs, page breaks as "\n")
    res = StyleResolver(d)
    for p in d.paragraphs:
        t = p.text.strip()
        if any(t.startswith(s) for s in args.starts):
            print("==", t[:60])
            for r in p.runs:
                f = res.format(r, p)
                print(f"   {f[1]:>4g}{'B' if f[2] else ' '} {f[0][:8]:8} {r.text!r:45} {raw(r)}")


if __name__ == "__main__":
    main()
