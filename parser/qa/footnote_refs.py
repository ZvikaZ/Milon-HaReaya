"""Footnote cross references print their note's number in the book.

A cross reference is a note's number mentioned again in the text, superscript like a footnote mark (texer:
\\footnotemark[n]). In the DOCX it is a NOTEREF field, naming the note inside the field's bookmark, or a number
typed by hand, naming the note with that number in Word's numbering of its section (numRestart eachSect). The book
numbers its notes per chapter and letter (debug.json: every page's footnotes, number_abs -> its number), so Word's
digits can name another note: until Nov 2026 the book printed them, and 17 of the 90 marks named another note of
their page or none (src/noterefs.py).

This reads the DOCX's XML on its own (not the parser's NoteRefs), pairs its cross references in order with the
\\footnotemark[n] of content.tex, and fails when the counts differ, when a mark prints another number than its
note's in the book, or when the note is in another chapter or letter (a number can't name it there).

    uv run python qa/footnote_refs.py [--docx NAME] [--tex tex/content.tex] [--debug debug.json] [--percent N]

Exit code 1 on any finding.
"""
import argparse
import bisect
import json
import os
import re
import sys
import zipfile
from typing import Dict, List, Optional, Tuple

from lxml import etree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def superscript_styles(styles_xml: bytes) -> set:
    """The character styles that set superscript, through their basedOn chain."""
    root = etree.fromstring(styles_xml)
    sup, based = {}, {}
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId")
        va = st.find(f"{W}rPr/{W}vertAlign")
        sup[sid] = None if va is None else va.get(W + "val") == "superscript"
        b = st.find(W + "basedOn")
        based[sid] = b.get(W + "val") if b is not None else None

    def resolve(sid, depth=0):
        if sid is None or depth > 20:
            return False
        return sup.get(sid) if sup.get(sid) is not None else resolve(based.get(sid), depth + 1)
    return {sid for sid in sup if resolve(sid)}


def run_text(r) -> str:
    return "".join(t.text or "" for t in r.iter(W + "t"))


def is_superscript(r, sup_styles: set) -> bool:
    va = r.find(f"{W}rPr/{W}vertAlign")
    if va is not None:
        return va.get(W + "val") == "superscript"
    rs = r.find(f"{W}rPr/{W}rStyle")
    return rs is not None and rs.get(W + "val") in sup_styles


def docx_refs(docx_path: str, percent: int) -> Tuple[List[dict], List[int]]:
    """The DOCX's cross references in order: {digits, note (the id it names, or None), para, context}; and the
    note ids of the footnote references in order (the marks' neighbours tell their parser page)."""
    z = zipfile.ZipFile(docx_path)
    body = etree.fromstring(z.read("word/document.xml")).find(W + "body")
    sup_styles = superscript_styles(z.read("word/styles.xml"))
    paras = list(body.iterchildren(W + "p"))
    limit = (len(paras) * percent) // 100 + 1  # parse.py's cut
    # pass 1: bookmarks -> the notes inside them; Word's sections -> their notes
    open_bm, bm_notes, sec_notes, sec_of = {}, {}, {}, {}
    sec, ends = 0, False
    for k, p in enumerate(paras):
        if ends:
            sec, ends = sec + 1, False
        sec_of[k] = sec
        for el in p.iter():
            if el.tag == W + "bookmarkStart":
                open_bm[el.get(W + "id")] = el.get(W + "name")
            elif el.tag == W + "bookmarkEnd":
                open_bm.pop(el.get(W + "id"), None)
            elif el.tag == W + "footnoteReference":
                n = int(el.get(W + "id"))
                sec_notes.setdefault(sec, []).append(n)
                for name in open_bm.values():
                    bm_notes.setdefault(name, []).append(n)
            elif el.tag == W + "sectPr":
                ends = True
    # pass 2: the cross references, and the order of the footnote references
    refs, order, fields = [], [], []
    for k, p in enumerate(paras[:limit + 1]):
        text = ""
        for el in p.iter():
            if el.tag == W + "fldChar":
                kind = el.get(W + "fldCharType")
                if kind == "begin":
                    fields.append({"instr": "", "result": False, "digits": "", "start": None})
                elif kind == "separate" and fields:
                    fields[-1]["result"] = True
                elif kind == "end" and fields:
                    f = fields.pop()
                    instr = f["instr"].split()
                    if len(instr) > 1 and instr[0] == "NOTEREF" and f["digits"]:
                        names = bm_notes.get(instr[1])
                        refs.append({"digits": f["digits"], "note": names[0] if names else None, "para": k,
                                     "context": f["start"], "pos": len(order), "how": "field"})
            elif el.tag == W + "instrText" and fields and not fields[-1]["result"]:
                fields[-1]["instr"] += el.text or ""
            elif el.tag == W + "footnoteReference":
                order.append(int(el.get(W + "id")))
            elif el.tag == W + "r":
                t = run_text(el)
                if fields and fields[-1]["result"]:
                    if fields[-1]["start"] is None:
                        fields[-1]["start"] = text[-40:]
                    fields[-1]["digits"] += t.strip()
                elif t.strip().isdigit() and is_superscript(el, sup_styles) and el.find(W + "footnoteReference") is None:
                    notes = sec_notes.get(sec_of[k], [])
                    n = int(t.strip())
                    refs.append({"digits": t.strip(), "note": notes[n - 1] if 0 < n <= len(notes) else None,
                                 "para": k, "context": text[-40:], "pos": len(order), "how": "typed"})
                text += t
    return refs, order


def note_texts(docx_path: str) -> Dict[int, str]:
    """Every note's text (by its id), to show what a mark names."""
    root = etree.fromstring(zipfile.ZipFile(docx_path).read("word/footnotes.xml"))
    return {int(fn.get(W + "id")): " ".join(run_text(p) for p in fn.iter(W + "p")).strip()
            for fn in root.iter(W + "footnote")}


# the commands that open a numbering of the notes (milon.tex: each ends with \resetfootnotecounter): a title, a chapter,
# a part on a new page, a letter. texer prints the parse's number (\myfootnote{n} = \footnote[n]), counted per parse
# page, and a parse page opens at these.
NUMBERING_OPENS = re.compile(r"\\(mybookname|mytitle|my\w*chapter|mypartsubsection|mylettertitle|myletterweaktitle"
                             r"|myletterslave)\b")


def numbering(tex: str) -> List[str]:
    """The notes run 1, 2, 3... and start again from 1 only after a command that opens a numbering. The Rav,
    2/12/2026 (ledger 8.11), of the letters he deleted in משיח וגאולה: "ימשיך במספור רציף ויהיה הערה 5 וכו'"."""
    out, prev, opened = [], 0, True
    for m in re.finditer(r"\\myfootnote\{(\d+)\}|" + NUMBERING_OPENS.pattern, tex):
        if not m.group(1):
            opened = True
            continue
        n = int(m.group(1))
        if n == 1 and not opened and prev:
            out.append(f"note 1 after note {prev} with no new chapter, part or letter between "
                       f"(…{tex[max(0, m.start() - 60):m.start()]!r})")
        elif n != 1 and n != prev + 1:
            out.append(f"note {n} after note {prev}")
        prev, opened = n, False
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--tex", default=os.path.join("tex", "content.tex"))
    ap.add_argument("--debug", default="debug.json")
    ap.add_argument("--percent", type=int, default=100)
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

    refs, order = docx_refs(os.path.join("input_dict", args.docx), args.percent)
    texts = note_texts(os.path.join("input_dict", args.docx))
    pages = json.load(open(args.debug, encoding="utf-8"))
    book: Dict[int, Tuple[int, str, int]] = {}  # note id -> (parser page, its name, the note's number in the book)
    for k, pg in enumerate(pages):
        for rel, fn in (pg.get("footnotes") or {}).items():
            book[fn["number_abs"]] = (k, str(pg["name"]), int(rel))
    tex = open(args.tex, encoding="utf-8").read()
    printed = re.findall(r"\\footnotemark\[(\d+)\]", tex)

    findings: List[str] = numbering(tex)
    if len(printed) != len(refs):
        findings.append(f"the DOCX has {len(refs)} cross references, content.tex {len(printed)} \\footnotemark: "
                        f"they can't be paired")
    for ref, shown in zip(refs, printed):
        note: Optional[int] = ref["note"]
        where = (f"para {ref['para']} (…{ref['context'] or ''}), {ref['how']}; the note: "
                 f"«{texts.get(note, '')[:50]}»")
        if note is None or note not in book:
            findings.append(f"prints {shown}: Word's {ref['digits']} names no note ({where})")
            continue
        page, name, number = book[note]
        # the mark's parser page: that of the footnote references around it
        here = {book[n][0] for n in order[max(0, ref["pos"] - 1):ref["pos"] + 1] if n in book}
        if here and page not in here:
            findings.append(f"prints {shown}: its note is in {name!r} (number {number} there), another chapter or "
                            f"letter ({where})")
        elif shown != str(number):
            findings.append(f"prints {shown}, its note's number in the book is {number} (Word {ref['digits']}; "
                            f"{where})")
    print(f"{len(refs)} footnote cross references ({sum(r['how'] == 'typed' for r in refs)} typed by hand), "
          f"{len(printed)} printed; {len(findings)} findings")
    for f in findings:
        print("  ", f)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
