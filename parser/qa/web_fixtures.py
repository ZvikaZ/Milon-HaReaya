"""The site's test fixtures (docs/site-tests.md, "Data for the tests").

    uv run python qa/web_fixtures.py               the spec book's fixtures, committed in site/test/fixtures/
    uv run python qa/web_fixtures.py --full PKL    the full book's headword texts, site/test/local/ (gitignored)

The spec book is input_dict/dict_check.docx, public in git, so its web data may be committed. This writes:
  site/test/fixtures/spec-webdata/   webber's output for it (without report.txt; toc.json's `built` fixed, so a
                                     rebuild with no change leaves git clean; index/aliases.json made up for the
                                     tests of old ids, made_up_aliases)
  site/test/fixtures/spec-heads.json [idx, headword text] per entry: the text heads.json's keys are normalized from
                                     (it is not in the site's data, which holds the keys and the display form)
  site/test/fixtures/normalize.json  the normalization contract: crafted strings (no book text) and what webber's
                                     normalize, variants, skeleton and hex2 make of them; search.ts must agree
--full PKL builds the full book from a saved parse (dict_100.pkl or a copy) into a temporary folder and writes
site/test/local/full-heads.json, for the same parity test on the whole book. Nothing of it may enter git.

It never runs main.py (which wipes tex/ and output/) and writes no pickle. A parse rewrites output/debug.txt,
output/debug_fix.txt, parser.log and brackets.csv: they are put back as they were.
"""
import json
import logging
import os
import pickle
import shutil
import sys
import tempfile

sys.path.insert(0, "src")

SITE_TEST = os.path.join("..", "site", "test")
FIX = os.path.join(SITE_TEST, "fixtures")
LOCAL = os.path.join(SITE_TEST, "local")
SPEC = "dict_check.docx"
KEEP = [os.path.join("output", "debug.txt"), os.path.join("output", "debug_fix.txt"), "parser.log", "brackets.csv"]
BUILT = "fixture"

# The normalization contract's inputs, by what each one tests (docs/site-tests.md, layer 2).
CASES = [
    # vowel points, shin/sin dots, rafe, meteg, qamats qatan, upper dot
    "בְּרֵאשִׁית", "שָׂדֶה", "אֱלֹהִים", "בֿ", "הָֽאָרֶץ", "חׇכְמָה", "אׄב",
    # cantillation
    "בְּרֵאשִׁ֖ית בָּרָ֣א", "וַיֹּ֥אמֶר",
    # the space-like marks: maqaf, paseq, sof pasuq, nun hafukha
    "כל־הארץ", "א׀ב", "סוף׃פסוק", "א׆ב",
    # geresh and gershayim, ASCII and curly quotes
    "רמב״ם", "ר׳ יהודה", 'רמב"ם', "ר' יהודה", "“אור”", "‘אור’", "קבצ' ב קלג",
    # bidi isolates and marks
    "⁦Ecce homo,⁩ אור", "‏אור‎", "⁧א⁨ב⁩",
    # final letters
    "מלך שלום אמן כף ארץ", "ךםןףץ",
    # Latin, with capitals and accents
    "Ecce Homo", "ÉCOLE Straße", "İstanbul", "éte", "ABC-def_ghi.jkl",
    # other scripts
    "Λόγος", "Москва", "سلام", "漢字",
    # digits
    "פרק 12 עמ' 3", "123abc", "٣ ۳", "קכ\"ג 5-7",
    # Yiddish ligatures, yod triangle, presentation forms (with a point and the alternative plus sign)
    "װױײ", "ׯ", "יִﬞײַﬠ﬩שׁﭏ", "שׂשׂ",
    # unassigned and edge code points of the Hebrew block
    "א׈ב", "א׫ב", "א֐ב",
    # punctuation, brackets, whitespace kinds
    "והאמונה, בחכמה! (ובתבונה)", "[עפ\"י פ\"א קעז].", "אור\tחושך\nיום", "א ב", "א ב", "השם-הגדול",
    "◊ אור °", "אור° חושך", "…אור…",
    # prefix letters and their limits (variants), spellings (skeleton)
    "והאור", "שבתורה", "ומה", "לב", "בהר", "כשהיה", "וכל", "שהשם", "וכשהיה", "בהם", "מהמה",
    "תיקון", "חוכמה", "וי", "יוי", "ויו", "חכמה", "ויכוח",
    # astral characters
    "😀אור", "𝔄𝔅",
    # empty and blank
    "", " ", "־",
]


def contract():
    from webber import hex2, normalize, skeleton, variants
    out = []
    for s in CASES:
        toks = normalize(s)
        out.append({"in": s, "normalize": toks,
                    "tokens": [{"t": t, "variants": variants(t), "skeleton": skeleton(t), "hex2": hex2(t)}
                               for t in toks]})
    return out


def heads_of(builder):
    return [[e["idx"], e["head"]] for e in builder.entries]


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=0)
        f.write("\n")
    print("wrote", path)


def made_up_aliases(b):
    """Stable ids (F7, docs/plan-stable-ids.md): the spec book is built without the registry, so its aliases.json is
    empty; the site's tests need an old id that leads to an entry and one that leads to nothing. Both are made up,
    in the ids' form (a number no build issued), the second with a headword the book has (its card's search)."""
    hw = [e for e in b.entries if e.get("kind") == "hw"]
    first, last = hw[0], hw[-1]
    return {first["base"] + "~90": first["id"], last["base"] + "~91": None}


def build_into(pages, folder):
    import webber
    webber.OUT = folder
    return webber.build(pages)


def spec():
    os.makedirs("output", exist_ok=True)
    # None: not there before the run, so it goes (until 18/11/2026 one the parse made was left behind)
    saved = {p: open(p, "rb").read() if os.path.exists(p) else None for p in KEEP}
    try:
        from parse import parse
        pages = parse(SPEC, 100)
        tmp = tempfile.mkdtemp(prefix="milon-spec-")
        try:
            b = build_into(pages, os.path.join(tmp, "webdata"))
            dest = os.path.join(FIX, "spec-webdata")
            shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(os.path.join(tmp, "webdata"), dest, ignore=shutil.ignore_patterns("report.txt"))
            toc_path = os.path.join(dest, "toc.json")
            toc = json.load(open(toc_path, encoding="utf-8"))
            toc["built"] = BUILT
            with open(toc_path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(toc, f, ensure_ascii=False, separators=(",", ":"))
            with open(os.path.join(dest, "index", "aliases.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(made_up_aliases(b), f, ensure_ascii=False, separators=(",", ":"))
            print("wrote", dest, "(%d entries)" % len(b.entries))
            write_json(os.path.join(FIX, "spec-heads.json"), heads_of(b))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        logging.shutdown()
        for p, data in saved.items():
            if data is None:
                if os.path.exists(p):
                    os.remove(p)
                continue
            with open(p, "wb") as f:
                f.write(data)
        print("put back as they were:", ", ".join(p for p, d in saved.items() if d is not None),
              "| removed, as they were not there:", ", ".join(p for p, d in saved.items() if d is None) or "none")
    write_json(os.path.join(FIX, "normalize.json"), contract())


def full(pkl, front_name="פתיחה.docx"):
    """as main.py --web builds it: the front matter (when its DOCX is there) before the dictionary"""
    with open(pkl, "rb") as f:
        pages = pickle.load(f)
    front = []
    if os.path.exists(os.path.join("input_dict", front_name)):
        from front import parse_front
        front, _ = parse_front(front_name)
    tmp = tempfile.mkdtemp(prefix="milon-full-")
    try:
        b = build_into(front + pages, os.path.join(tmp, "webdata"))
        os.makedirs(LOCAL, exist_ok=True)
        write_json(os.path.join(LOCAL, "full-heads.json"), heads_of(b))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("(compare with parser/webdata only when it was built from the same parse)")


if __name__ == "__main__":
    os.makedirs(FIX, exist_ok=True)
    if "--full" in sys.argv:
        full(sys.argv[sys.argv.index("--full") + 1])
    else:
        spec()
