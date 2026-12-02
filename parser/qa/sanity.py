"""What a proofreader would flag at a glance, beyond the other checks: rules of the print (pass/fail) and slips
in the DOCX's text (listed for the Rav, they don't fail: the text is his).

    uv run python qa/sanity.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--show N]

Print (exit 1 on any):
  log      tex/milon.log: no missing character (a glyph the font hasn't: printed as nothing), no overfull line (text
           into the margin), no undefined reference, no LaTeX error. Loose lines (underfull, badness 10000) are
           counted only.
  edges    no line opens with a mark that closes something (. , : ; ? ! ) ]) and none ends with a bracket that
           opens, in the body or in the footnotes (read in a reader's order, qa/text_oracle.py). TeX breaks a line
           only at a space, so such a line means a space beside the mark: when the DOCX has it, the slip is the
           text's (listed under "spacing" below), otherwise the print's.
  diamonds every ◊ of the body at one size: "המעוינים אמורים להיות באותו גודל בכל הספר (עדיף הגודל הקטן יותר)"
           (the Rav, input_dict/rejects.docx). A ◊ in a footnote is a mention of the sign ("סומן ב◊◊"), at the
           note's size.
DOCX, for the Rav (output/sanity.txt holds every case):
  spacing  a space before a closing mark or after an opening bracket ("כלב ,", "( כמו"), a paragraph that ends
           with an opening bracket or opens with a closing mark.
  brackets a paragraph or a note whose ( ) or [ ] don't pair up ("[עפ"י מ"ר 461-462.["); a list's number ("א)",
           "ב].") is not a bracket.
  sections "במדור X" whose words are in no section or sub-section heading of the book (each name once). Spelled with
           or without ו/י ("תאורים" for "תיאורים", "מות" for "מוות"), a one-word section and the entry without the comma
           ("במדור משה נבואה עליונה") and another book's section in quotes ("במדור 'ארחות הלכה'") are names.
  doubled  a particle twice in a row ("של של"): Rav Kook's doubled words ("למעלה למעלה", "הוא הוא") are his style.
  repeated a line (a paragraph, or a piece of one between line breaks) of six words or more that the next line
           repeats from its start: a line written twice, the first copy whole or cut off. The DOCX of Nov 2026: in
           "קרבת אלהים" (פסוקים ובטויי חז"ל) "◊ גילוי קרבת אלהים ... בה [עפ"י ע"א ג ב" ends a paragraph after a line
           break, and the next paragraph is the same line whole; question 23 described it only as an unclosed
           bracket, and the Rav could not find it (answers of 18/11/2026).
  pictures a picture in the body: the book prints none (parse.py warns of each too).
(Tried and dropped, Nov 2026: a word marked ° with no headword it leads to, the Rav's "אינו מקפיץ לערך" on the
website: 4414 of the book's marked words match no headword, nearly all inflected forms, "השפעתו°" for the entry
"השפעה": a list that long says nothing.)
"""
import argparse
import collections
import json
import os
import re
import sys
import unicodedata
import zipfile
from typing import Dict, Iterator, List, Set, Tuple

from lxml import etree

sys.path.insert(0, os.path.dirname(__file__))
import pdfmodel  # noqa: E402
from footnote_refs import superscript_styles  # noqa: E402
from text_oracle import W, bidi, clean, group_lines, line_tokens, paragraph_runs, tokens_of  # noqa: E402

CLOSERS, OPENERS = ".,:;?!)]", "(["
NIKUD = re.compile(r"[֑-ׇ]")
# particles: twice in a row is a slip of the keyboard (a content word twice is the style: "למעלה למעלה")
PARTICLES = {"של", "את", "על", "כי", "אשר", "גם", "אם", "או", "עם", "מן", "אבל", "רק", "כמו", "אך", "ולא", "וגם",
             "בו", "בה", "במדור"}  # (not "הוא הוא", "הם הם": emphatic; nor "אל אל חי"; nor "לה", "לו": "שמות לה לה" is 35:35)
NOT_A_NAME = ("זה", "הנל", "הקודם", "הבא", "הזה")  # "במדור זה": this section
REPEATED_MIN = 6  # words: a shorter line repeated may be the text's ("ע' במדור זה, ...")
SPACE_BEFORE = re.compile(r"\s+([" + re.escape(CLOSERS) + r"])")
SPACE_AFTER = re.compile(r"([" + re.escape(OPENERS) + r"])\s+")


# ---------------------------------------------------------------- DOCX
def docx_paragraphs(docx_path: str, percent: int) -> Iterator[Tuple[tuple, str]]:
    """(where, text) of every body paragraph and every footnote paragraph, as Word shows them (text_oracle)."""
    z = zipfile.ZipFile(docx_path)
    sup = superscript_styles(z.read("word/styles.xml"))
    directions = bidi.Directions(etree.fromstring(z.read("word/styles.xml")))
    paras = list(etree.fromstring(z.read("word/document.xml")).find(W + "body").iterchildren(W + "p"))
    notes = []
    for k, p in enumerate(paras[:(len(paras) * percent) // 100 + 2]):  # parse.py's cut
        yield ("body", k), "".join(t for t, _ in paragraph_runs(p, sup, directions))
        notes += [r.get(W + "id") for r in p.iter(W + "footnoteReference")]
    fns = {fn.get(W + "id"): fn for fn in etree.fromstring(z.read("word/footnotes.xml")).iter(W + "footnote")}
    for n in notes:
        for p in fns[n].iter(W + "p"):
            yield ("note", int(n)), "".join(t for t, _ in paragraph_runs(p, sup, directions))


def first(text: str) -> str:
    toks = tokens_of(clean(text))
    return toks[0] if toks else ""


def last(text: str) -> str:
    toks = tokens_of(clean(text))
    return toks[-1] if toks else ""


def spacing(where, text: str, explained: Set[tuple]) -> List[str]:
    """The text's spaces beside a mark; explained gets (mark, its word) for the print's edges."""
    out = []
    for m in SPACE_BEFORE.finditer(text):
        explained.add(("open", m.group(1), first(text[m.end():])))
        out.append(f"{where}: space before «{m.group(1)}»: …{text[max(0, m.start() - 30):m.end() + 20]}…")
    for m in SPACE_AFTER.finditer(text):
        explained.add(("end", m.group(1), last(text[:m.start()])))
        out.append(f"{where}: space after «{m.group(1)}»: …{text[max(0, m.start() - 20):m.end() + 30]}…")
    t = text.strip()
    if t and t[-1] in OPENERS:
        explained.add(("end", t[-1], last(t[:-1])))
        out.append(f"{where}: ends with «{t[-1]}»: …{t[-50:]}")
    if t and t[0] in CLOSERS:
        explained.add(("open", t[0], first(t[1:])))
        out.append(f"{where}: opens with «{t[0]}»: {t[:50]}…")
    return out


def plain(word: str) -> str:
    return NIKUD.sub("", unicodedata.normalize("NFC", word)).replace("״", "").replace("׳", "").replace('"', "")


def skeleton(word: str) -> str:
    """A word without its matres lectionis after the first letter: "תאורים" and "תיאורים", "מות" and "מוות", "ענינו" and
    "עניינו" are one name (the book spells a section's name both ways)."""
    return word[:1] + re.sub("[וי]", "", word[1:])


def heading_words(debug_json: str) -> List[Tuple[int, Set[str]]]:
    """Every section and sub-section heading: (its number of words, its words' skeletons, with and without a leading
    ו or ה)."""
    out = []
    for page in json.load(open(debug_json, encoding="utf-8")):
        for kind, text in page["items"]:
            if kind.startswith("heading") and kind != "heading_letter" and text.strip():
                words = plain(bidi.strip(text).replace("־", " ")).split()
                out.append((len(words), {skeleton(v) for w in words
                                         for v in (w, w[1:] if w[:1] in "וה" and len(w) > 2 else w)}))
    return out


def names_a_section(ref: List[str], headings: List[Tuple[int, Set[str]]]) -> bool:
    """"במדור X Y": X Y are words of one heading; or X is a heading of one word, and Y the entry in it, the comma left
    out ("במדור משה נבואה עליונה", "במדור אותיות עי"ן")."""
    def has(h, w):
        return skeleton(w) in h or (w[:1] in "וה" and skeleton(w[1:]) in h)
    return any(all(has(h, w) for w in ref[:2]) or (n == 1 and has(h, ref[0])) for n, h in headings)


def pictures(docx_path: str, percent: int) -> List[str]:
    """A picture in the body (w:drawing, w:pict, w:object): the book prints none, so it's for the Rav to say whether
    it belongs in the book (the DOCX of Nov 2026: one, a page of "אלימה רבתי" after "אתרא דיראה עילאה")."""
    z = zipfile.ZipFile(docx_path)
    paras = list(etree.fromstring(z.read("word/document.xml")).find(W + "body").iterchildren(W + "p"))
    out, before = [], ""
    for k, p in enumerate(paras[:(len(paras) * percent) // 100 + 2]):
        for pic in p.iter(W + "drawing", W + "pict", W + "object"):
            ext = next((e for e in pic.iter() if e.tag.endswith("}extent")), None)
            size = (f" {int(ext.get('cx')) / 360000:.1f}x{int(ext.get('cy')) / 360000:.1f}cm"
                    if ext is not None else "")
            out.append(f"body #{k}: a picture{size} after «…{before[-60:]}»")
        text = "".join(t.text or "" for t in p.iter(W + "t")).strip()
        before = text or before
    return out


def docx_checks(paragraphs, headings: List[Tuple[int, Set[str]]], explained: Set[tuple]) -> Dict[str, List[str]]:
    out = {"spacing": [], "brackets": [], "sections": [], "doubled": [], "repeated": [], "pictures": []}
    refs = collections.Counter()
    # the last line read, for "repeated": where it is, its tokens (in the body across paragraphs, in a footnote
    # within the note: two notes may say the same, "ע' ת"ז קג" twice)
    prev = (None, [])
    for where, text in paragraphs:
        out["spacing"] += spacing(where, text, explained)
        for line in text.split("\n"):
            toks = tokens_of(clean(line))
            if not toks:
                continue
            pwhere, before = prev
            same = pwhere is not None and (pwhere == where or pwhere[0] == where[0] == "body")
            if same and len(before) >= REPEATED_MIN and toks[:len(before)] == before:
                out["repeated"].append(f"{where}: «{' '.join(before[:8])}…» ({len(before)} words), and the next "
                                       f"line opens with it: …{' '.join(toks[len(before) - 3:len(before) + 5])}…")
            prev = (where, toks)
        words = tokens_of(clean(text))
        stack, bad = [], False
        for k, w in enumerate(words):
            if w in "([":
                stack.append(w)
            elif w in ")]":
                if not stack or stack[-1] != {")": "(", "]": "["}[w]:
                    # a list's number, "א) ... ב) ..." (ארבע רוחות) or "א]. ... ב]." (a quote of the מלבי"ם in a
                    # note): a closer after a lone letter that opens nothing. Until Nov 2026 these 3 were listed.
                    if not (k and re.fullmatch(r"[א-ת]['׳]?", words[k - 1])):
                        bad = True
                else:
                    stack.pop()
        if bad or stack:
            out["brackets"].append(f"{where}: {text.strip()[:110]}")
        for k, w in enumerate(words):
            if k and w == words[k - 1] and plain(w) in PARTICLES:
                out["doubled"].append(f"{where}: «{w} {w}» in …{' '.join(words[max(0, k - 6):k + 5])}…")
        for m in re.finditer(r"במדור ((?:[א-ת\"'״׳]+ ){0,3}[א-ת\"'״׳]+)", text):
            if m.group(1)[:1] in "'׳\"״":
                continue  # a section of another book: "הליכות שלמה... במדור 'ארחות הלכה' הערה 18"
            ref = [plain(w) for w in m.group(1).split()]
            if ref[0] in NOT_A_NAME or ref[0] == "במדור":  # "במדור במדור זה": under "doubled"
                continue
            if not names_a_section(ref, headings):
                refs[" ".join(m.group(1).split()[:3])] += 1
    out["sections"] = [f"«במדור {r}…» ×{n}" for r, n in refs.most_common()]
    return out


# ---------------------------------------------------------------- print
def log_check(path: str) -> Dict[str, int]:
    log = open(path, encoding="utf-8", errors="replace").read()
    return {"missing character": log.count("Missing character"),
            "overfull line": log.count("Overfull \\hbox"),
            "undefined reference": len(re.findall(r"Reference .* undefined|There were undefined", log)),
            "LaTeX error": len(re.findall(r"^! ", log, re.M)),
            "loose line (badness 10000, not a failure)": log.count("Underfull \\hbox (badness 10000)")}


def page_lines(page):
    """(where, spans, in a footnote) of every printed line: the body's columns and the footnotes."""
    for col in ("R", "L"):
        for ln in page.column(col):
            yield f"p{page.number} {col} y{ln.baseline:.0f}", [s for s in ln.spans if not s.is_mark], False
    for ln in group_lines(page.footnote_spans):
        yield f"p{page.number} notes y{ln[0].baseline:.0f}", [s for s in ln if not s.is_mark], True


def box(spans) -> tuple:
    return (min(s.bbox[0] for s in spans), min(s.bbox[1] for s in spans),
            max(s.bbox[2] for s in spans), max(s.bbox[3] for s in spans))


def print_checks(pages, explained: Set[tuple]) -> Dict[str, List[tuple]]:
    """{rule: [(page, bbox, message)]}."""
    out: Dict[str, List[tuple]] = {"edges": [], "diamonds": []}
    sizes = collections.Counter()
    where_size: Dict[float, List[tuple]] = {}
    for page in pages:
        for where, spans, note in page_lines(page):
            toks = line_tokens(spans, True, note)
            if not toks:
                continue
            text = " ".join(toks)
            if toks[0] in CLOSERS and ("open", toks[0], toks[1] if len(toks) > 1 else "") not in explained:
                out["edges"].append((page.number, box(spans), f"{where}: opens with «{toks[0]}»: {text[:70]}"))
            if toks[-1] in OPENERS and ("end", toks[-1], toks[-2] if len(toks) > 1 else "") not in explained:
                out["edges"].append((page.number, box(spans), f"{where}: ends with «{toks[-1]}»: …{text[-70:]}"))
        for s in [s for ln in page.lines for s in ln.spans] + page.headings:
            # (and the black ♦, the same separator: the DOCX of 2/12/2026, ledger 8.18)
            if "◊" in s.text or "♦" in s.text:
                size = round(s.size, 1)
                sizes[size] += s.text.count("◊") + s.text.count("♦")
                where_size.setdefault(size, []).append(
                    (page.number, s.bbox, f"p{page.number} y{s.baseline:.0f} «{s.text.strip()[:40]}»"))
    if len(sizes) > 1:
        common = sizes.most_common(1)[0][0]
        for size in sorted(sizes):
            if size != common:
                out["diamonds"] += [(p, b, f"◊ at {size}pt (the rest: {common}pt): {w}") for p, b, w in where_size[size]]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default=os.path.join("tex", "milon.pdf"))
    ap.add_argument("--log", default=os.path.join("tex", "milon.log"))
    ap.add_argument("--debug-json", default="debug.json")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--show", type=int, default=5)
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    explained: Set[tuple] = set()
    content = docx_checks(docx_paragraphs(os.path.join("input_dict", args.docx), args.percent),
                          heading_words(args.debug_json), explained)
    content["pictures"] = pictures(os.path.join("input_dict", args.docx), args.percent)
    fails = 0
    print("print:")
    for what, n in log_check(args.log).items():
        bad = n and "not a failure" not in what
        fails += bool(bad)
        print(f"  {'FAIL' if bad else 'ok  '} log: {n} {what}")
    found = {what: [msg for _, _, msg in rows] for what, rows in print_checks(pdfmodel.load(args.pdf), explained).items()}
    for what, rows in found.items():
        fails += bool(rows)
        print(f"  {'FAIL' if rows else 'ok  '} {what}: {len(rows)}")
        for r in rows[:args.show]:
            print(f"         {r}")
    os.makedirs("output", exist_ok=True)
    with open(os.path.join("output", "sanity.txt"), "w", encoding="utf-8") as f:
        for what, rows in list(found.items()) + list(content.items()):
            f.write(f"===== {what}: {len(rows)}\n" + "".join(r + "\n" for r in rows))
    print("DOCX, for the Rav (every case: output/sanity.txt):")
    for what, rows in content.items():
        print(f"  {what}: {len(rows)}")
        for r in rows[:args.show]:
            print(f"         {r}")
    print(f"{'FAILED' if fails else 'PASS'}: {fails} print rules broken")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
