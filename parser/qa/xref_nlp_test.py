"""The Hebrew model's readings in the circle links (docs/plan-xref-nlp-build.md): webber.build on made-up pages with
made-up readings and fixes, in a temporary folder: it never touches webdata/, xref_readings.json or xref_fixes.csv.

    uv run python qa/xref_nlp_test.py          (from parser/; exit 1 on any failure; qa/check_web.py runs it)
"""
import contextlib
import csv
import glob
import io
import itertools
import json
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, "src")
import webber  # noqa: E402

FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL:", what)


# today's loose_keys, before the readings (frozen here: the new one with no reading must equal it, R1.4)
def loose_keys_today(self, toks, exact=False, frozen=()):
    forms = []
    for j, t in enumerate(toks):
        f = [(t, 0, None)]
        if t in frozen:
            forms.append(f)
            continue
        if j == 0:
            f += [(v, 1, "prefix") for v in webber.variants(t)]
        elif t.startswith("ה") and len(t) >= 4:
            f.append((t[1:], 1, "article"))
        f += [(m, c + 2, "inflection") for (b, c, _) in list(f) for m in self.lemmas(b)]
        forms.append(f[:16])
    combos = []
    for combo in itertools.islice(itertools.product(*forms), 1500):
        cost = sum(c for _, c, _ in combo)
        if cost == 0 and not exact:
            continue
        rules = sorted(set(r for _, _, r in combo if r))
        combos.append((cost, " ".join(x for x, _, _ in combo), "+".join(rules) or "exact"))
    combos.sort(key=lambda x: x[0])
    seen, out = set(), []
    for _, key, rule in combos:
        if key not in seen:
            seen.add(key)
            out.append((key, rule))
    return out


HEADS = ["שכל", "כלי", "ירושלים", "הרשעה", "רשעה", "גבורה", "גבור", "דמיון"]
NOTE = "הערה על שכלי° כאן"


def pages():
    """one section: the headwords, an entry with the circle words, a note on it, and a second entry naming the same
    note again (one request for the note: R1 suggestion)"""
    items = []
    for hw in HEADS:
        if items:
            items.append(["new_line", "\n\n"])
        items.append(["subject_normal", hw])
        items.append(["definition_normal", " - ערך לבדיקה של %s" % hw])
    items += [["new_line", "\n\n"], ["subject_normal", "בדיקה"],
              ["definition_normal", " - פועל שכלי° שלא עלה, בירושלים° ובגבורה°, ראה הרשעה־העולמית°"],
              ["footnote", "1"], ["definition_normal", " סוף."],
              ["new_line", "\n\n"], ["subject_normal", "שנייה"], ["definition_normal", " - שוב"],
              ["footnote_recurrence", "1"], ["definition_normal", " שם."]]
    return [dict(name="מדור בדיקה", items=items, appear_in_toc=True,
                 footnotes={1: {"content": [{"style": "definition_small", "text": NOTE}]}})]


def build(tmp, **kw):
    webber.OUT = os.path.join(tmp, "webdata")
    with contextlib.redirect_stdout(io.StringIO()):
        return webber.build(pages(), **kw)


def links(tmp):
    """{word: [target ids]} of the circle words in the chunks"""
    out = {}
    for fn in sorted(glob.glob(os.path.join(tmp, "webdata", "chunks", "*.html"))):
        with open(fn, encoding="utf-8") as f:
            for to, w in re.findall(r'<a class="x" data-to="([^"]+)">([^<]+)°</a>', f.read()):
                out.setdefault(w, []).append(to)
    return out


def report_line(tmp):
    with open(os.path.join(tmp, "webdata", "report.txt"), encoding="utf-8") as f:
        return next(x for x in f.read().splitlines() if x.startswith("xref readings:"))


def write_readings(tmp, b, by_word):
    """a readings file giving by_word[word] to every request of that word"""
    path = os.path.join(tmp, "readings.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"_rev": "test", "_tf": "test", "readings": {
            k: by_word[w] for k, _, _, _, w in b.requests if w in by_word}}, f, ensure_ascii=False)
    return path


def main():
    tmp = tempfile.mkdtemp(prefix="milon-xref-nlp-")
    try:
        b = build(tmp)
        ids = {e["hw"]: e["id"] for e in b.entries}
        today = links(tmp)
        # without readings: today's rules (שכלי = ש+כלי: a prefix costs less than an inflection)
        check(today.get("שכלי") == [ids["כלי"], ids["כלי"]], "no readings: שכלי links to כלי, %s" % today.get("שכלי"))
        check(today.get("בירושלים") == [ids["ירושלים"]], "no readings: בירושלים links to ירושלים")
        check(today.get("ובגבורה") == [ids["גבורה"]], "no readings: ובגבורה links to גבורה")
        check(today.get("הרשעה־העולמית") == [ids["הרשעה"]],
              "no readings: הרשעה־העולמית links to הרשעה (shortened, as written first): %s" % today.get("הרשעה־העולמית"))

        # the requests: the entry's paragraph and the note's, as printed (marks and ° off), each word's span
        reqs = {(w, p): (s, e) for _, p, s, e, w in b.requests}
        para = "בדיקה - פועל שכלי שלא עלה, בירושלים ובגבורה, ראה הרשעה־העולמית סוף."
        s = para.index("שכלי")
        check(reqs.get(("שכלי", para)) == (s, s + 4), "the entry's paragraph and span: %s" % sorted(reqs))
        note = NOTE.replace("°", "")
        check(reqs.get(("שכלי", note)) == (note.index("שכלי"), note.index("שכלי") + 4), "the note's paragraph and span")
        check(sum(1 for _, p, _, _, _ in b.requests if p == note) == 1, "a note named twice: one request")
        check(b.circle_place("לא בספר", b.entries[-1]) == (None, 0), "a text not in its entry: no paragraph")
        check("no readings file 0" in report_line(tmp) and "with 0" in report_line(tmp),
              "no readings passed: counted as none, not as a missing file: %s" % report_line(tmp))

        # with readings
        rd = {"שכלי": {"prefix": "", "lemmas": ["כלי"]},          # as DictaBERT reads it: no prefix, lemma כלי
              "בירושלים": {"prefix": "", "lemmas": [None]},       # read as one word: the prefix form still links
              "ובגבורה": {"prefix": "וב", "lemmas": ["גבור"]},     # the lemma never beats a prefix form that is a headword
              "הרשעה־העולמית": {"prefix": "ה", "lemmas": [None, None]}}
        path = write_readings(tmp, b, rd)
        b2 = build(tmp, readings=path)
        got = links(tmp)
        check(got.get("שכלי") == [ids["שכל"], ids["שכל"]], "reading: שכלי links to שכל, %s" % got.get("שכלי"))
        check(got.get("בירושלים") == [ids["ירושלים"]], "reading of no prefix: בירושלים still links (never dropped)")
        check(got.get("ובגבורה") == [ids["גבורה"]], "the surface guard: ובגבורה links to גבורה, not גבור: %s"
              % got.get("ובגבורה"))
        check(got.get("הרשעה־העולמית") == [ids["הרשעה"]],
              "reading prefix ה: הרשעה־העולמית keeps הרשעה, not רשעה (%s)" % got.get("הרשעה־העולמית"))
        check("with 5," in report_line(tmp), "the report counts the readings: %s" % report_line(tmp))
        check(sorted(w for _, w, _, _ in b2.nlp_changed) == ["שכלי", "שכלי"], "the report lists the changed links: %s"
              % b2.nlp_changed)

        # a reading with a prefix the word takes: as written goes last
        b2._reading = {"prefix": "ה", "lemmas": [None]}
        check(b2.loose_keys(["הרשעה"], exact=True)[0][0] == "הרשעה", "prefix ה alone keeps the word as written first")
        b2._reading = {"prefix": "ב", "lemmas": [None]}
        check(b2.loose_keys(["בירושלים"], exact=True)[-1][0] == "בירושלים", "prefix ב: as written goes last")
        b2._reading = None

        # no reading: exactly today's list, on every circle word and crafted phrases (R1.4)
        toks_list = [webber.normalize(w) for _, _, _, _, w in b.requests] + [
            ["והשכל"], ["בהויה"], ["מצותיה"], ["שבעת", "הימים"], ["רוח", "הקדש"], ["אור", "העליון", "הגדול"],
            ["ולבושיה"], ["שני", "היודין"], ["כנסי"]]
        for toks in toks_list:
            for exact in (False, True):
                for frozen in ((), set(toks[:1])):
                    check(b.loose_keys(toks, exact=exact, frozen=frozen) ==
                          loose_keys_today(b, toks, exact=exact, frozen=frozen),
                          "no reading = today's loose_keys: %s exact=%s frozen=%s" % (toks, exact, bool(frozen)))

        # fixes: every occurrence of the word in the entry, rule "fixed"; an unknown target fails the build
        fixes = os.path.join(tmp, "fixes.csv")
        bad_id = ids["בדיקה"]
        with open(fixes, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["entry", "word", "target", "note"])
            w.writerow([bad_id, "בירושלים", ids["דמיון"], "a test"])
            w.writerow([bad_id, "ובגבורה", "-", "a test: no link"])
        b3 = build(tmp, readings=path, fixes=fixes)
        got = links(tmp)
        check(got.get("בירושלים") == [ids["דמיון"]], "a fix overrides the rules: %s" % got.get("בירושלים"))
        check("ובגבורה" not in got and (bad_id, "ובגבורה") in b3.unresolved, "a fix to '-': no link")
        check(b3.xrule["fixed"] == 1 and not any(r == "fixed" for r, *_ in b3.loose), "a fix counts as fixed, not loose")
        with open(fixes, "a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow([bad_id, "שכלי", "מדור בדיקה/אין-כזה", "a test"])
        try:
            build(tmp, readings=path, fixes=fixes)
            check(False, "a fix to an unknown entry fails the build")
        except ValueError:
            pass

        # a readings path that is missing: today's links, counted
        build(tmp, readings=os.path.join(tmp, "none.json"))
        check(links(tmp) == today, "a missing readings file: today's links")
        check("no readings file 1" in report_line(tmp), "a missing readings file is counted: %s" % report_line(tmp))

        # the readings are read only from the path passed (R1.2, R2.3): a build with none never loads a file
        calls = []
        real = webber.load_readings
        webber.load_readings = lambda p: calls.append(p) or real(p)
        try:
            build(tmp)
        finally:
            webber.load_readings = real
        check(not calls and links(tmp) == today, "no readings passed: no file read, today's links")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("xref_nlp_test: %s" % ("PASS" if not FAILS else "%d FAILED" % len(FAILS)))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
