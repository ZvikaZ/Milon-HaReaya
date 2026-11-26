"""Stable entry ids (F7, docs/plan-stable-ids.md, section 7): the registry's rules on made-up entries, and
webber.build with a registry on made-up pages, in temporary folders: it never touches webdata/ or web_ids.json.

    uv run python qa/ids_test.py          (from parser/; exit 1 on any failure; qa/check_web.py runs it)

Each case names the review point it pins (R/S/T in the plan).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, "src")
import webids  # noqa: E402

FAILS = []
LONG = "ראשית כל דבר היא האהבה העליונה המקיפה את כל העולמות כולם יחד"   # 13 words
LONG2 = "מדת הדין היא הגבול שהחסד צריך לו כדי שיתקיים העולם ולא יתבטל במציאותו"
LONG3 = "כל הנשמות כולן יוצאות ממקור אחד ושבות אליו בסוף כל הדורות כולם"


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL:", what)


def entry(base, kind, head, body, src="", fn=""):
    p = webids.prints(head, body, src, fn)
    p.update(base=base, kind=kind)
    return p


def A(body=LONG):
    return entry("ערכים/אהבה", "hw", "אהבה", body)


def short(head, body):
    return entry("ערכים/" + head, "hw", head, body)


def book_order(entries):
    seen = {}
    out = []
    for e in entries:
        k = (e["kind"], e["base"])
        seen[k] = seen.get(k, 0) + 1
        out.append(webids.make_id(e["base"], e["kind"], seen[k]))
    return out


def seed(entries, stamp="s0"):
    reg = webids.Registry("unused.json")
    a = webids.Assignment()
    a.ids, a.how = book_order(entries), ["seed"] * len(entries)
    webids.record(reg, entries, a, stamp)
    return reg


def step(reg, entries, stamp):
    a = webids.assign(entries, reg)
    webids.record(reg, entries, a, stamp)
    return a


def cases():
    a1, a2, a3 = A(LONG), A(LONG2), A(LONG3)
    other = short("תורה", "ע' במדור תורה.")

    # no registry: book order, as webber always numbered
    ids = book_order([a1, a2, a3, other])
    check(ids == ["ערכים/אהבה", "ערכים/אהבה~2", "ערכים/אהבה~3", "ערכים/תורה"], "book order: %r" % ids)

    # inserted before: A, B, C keep theirs, the new one is ~4
    reg = seed([a1, a2, a3])
    new = A("אהבה חדשה שהרב הוסיף לפני כל האחרות במהדורה הזאת של הספר")
    a = step(reg, [new, a1, a2, a3], "s1")
    check(a.ids == ["ערכים/אהבה~4", "ערכים/אהבה", "ערכים/אהבה~2", "ערכים/אהבה~3"], "inserted before: %r" % a.ids)

    # deleted: ~2 retired, alias null, never reissued
    reg = seed([a1, a2, a3])
    a = step(reg, [a1, a3], "s1")
    check(a.ids == ["ערכים/אהבה", "ערכים/אהבה~3"], "deleted: kept %r" % a.ids)
    check(a.retired == {"ערכים/אהבה~2": None}, "deleted: retired %r" % a.retired)
    fresh = A("ועוד אהבה אחרת לגמרי שאין בה דבר מן הקודמות כלל ועיקר")
    a = step(reg, [a1, a3, fresh], "s2")
    check(a.ids[2] == "ערכים/אהבה~4", "deleted: a later new entry is ~4, not ~2: %r" % a.ids)

    # back (R5, R14): B restored -> ~2 again, its alias gone
    a = step(reg, [a1, a2, a3, fresh], "s3")
    check(a.ids[1] == "ערכים/אהבה~2" and a.how[1] == "back", "back: %r %r" % (a.ids, a.how))
    check(reg.rows["ערכים/אהבה~2"]["alias"] is None and reg.live("ערכים/אהבה~2"), "back: live, no alias")

    # edited a little: kept by the fuzzy match; beyond recognition: retired, fresh
    reg = seed([a1, a2, a3])
    c2 = A(LONG3.replace("ממקור", "מן המקור"))
    a = step(reg, [a1, a2, c2], "s1")
    check(a.ids[2] == "ערכים/אהבה~3" and a.how[2] == "fuzzy", "edited: %r %r" % (a.ids, a.how))
    reg = seed([a1, a2, a3])
    c3 = A("טקסט שונה לחלוטין שאין בו אף מילה מן הנוסח הקודם של הערך הזה")
    a = step(reg, [a1, a2, c3], "s1")
    check(a.ids[2] == "ערכים/אהבה~4" and a.retired.get("ערכים/אהבה~3", "x") is None,
          "rewritten: %r %r" % (a.ids, a.retired))

    # short entries are never fuzzy (R1): a changed "ע' במדור" entry gets a fresh id
    s1, s2 = short("שבת", "ע' במדור תורה."), short("שבת", "ע' במדור נפשיות.")
    reg = seed([s1])
    a = step(reg, [s2], "s1")
    check(a.ids == ["ערכים/שבת~2"] and a.retired == {"ערכים/שבת": None}, "short never fuzzy: %r %r" % (
        a.ids, a.retired))

    # equal entries (S9): a third copy inserted before two -> both old ids live, one new id
    e1 = short("ראה", "ע' במדור משכן ומקדש.")
    reg = seed([e1, e1])
    a = step(reg, [e1, e1, e1], "s1")
    check(sorted(a.ids) == ["ערכים/ראה", "ערכים/ראה~2", "ערכים/ראה~3"] and not a.retired,
          "equal entries: %r" % a.ids)

    # a short body under a new headword (S2, T2): no alias
    x = short("כפרת", "ע' במדור משכן ומקדש.")
    y = short("כפרה", "ע' במדור משכן ומקדש.")
    reg = seed([x])
    a = step(reg, [y], "s1")
    check(a.retired == {"ערכים/כפרת": None}, "short body, new headword: %r" % a.retired)

    # revived before fuzzy (S1): an entry back unchanged gets its own old id, not a close live one's
    b_old = A(LONG2)
    near = A(LONG2.replace("ולא", "ושלא"))       # another entry, close to it
    reg = seed([a1, b_old, near])                # ~2 = b_old, ~3 = near
    step(reg, [a1, near], "s1")                  # ~2 retired, ~3 live
    a = step(reg, [a1, b_old], "s2")             # b_old back, near gone: b_old must not take near's ~3
    check(a.ids == ["ערכים/אהבה", "ערכים/אהבה~2"] and a.how[1] == "back",
          "revived before fuzzy: %r %r" % (a.ids, a.how))
    check(a.retired == {"ערכים/אהבה~3": None}, "revived before fuzzy: near retired %r" % a.retired)

    # headword renamed: fresh id in the new base, the old one led to it (bodyhash, a long body)
    reg = seed([a1, other])
    renamed = entry("ערכים/האהבה", "hw", "האהבה", LONG)
    a = step(reg, [renamed, other], "s1")
    check(a.ids[0] == "ערכים/האהבה" and a.retired == {"ערכים/אהבה": "ערכים/האהבה"}, "renamed: %r %r" % (
        a.ids, a.retired))
    # ... and undone (T3): A back, A' led to A
    a = step(reg, [a1, other], "s2")
    check(a.ids[0] == "ערכים/אהבה" and a.how[0] == "back", "rename undone: %r %r" % (a.ids, a.how))
    check(reg.rows["ערכים/האהבה"]["alias"] == "ערכים/אהבה", "rename undone: A' -> A, got %r" %
          reg.rows["ערכים/האהבה"]["alias"])
    als = webids.aliases(reg, a.ids)
    check(als == {"ערכים/האהבה": "ערכים/אהבה"}, "rename undone: aliases.json %r" % als)

    # section renamed: every id led to its new one (full)
    reg = seed([a1, a2])
    m1 = entry("כללי/אהבה", "hw", "אהבה", LONG)
    m2 = entry("כללי/אהבה", "hw", "אהבה", LONG2)
    a = step(reg, [m1, m2], "s1")
    check(a.retired == {"ערכים/אהבה": "כללי/אהבה", "ערכים/אהבה~2": "כללי/אהבה~2"} and a.kept == 2,
          "section renamed: %r kept %d" % (a.retired, a.kept))

    # section renamed (section_renames.csv): a short entry, whose text proves nothing, led to its id in the new
    # section; without the rename, to nothing
    s_old = entry("ערכים/שבת", "hw", "שבת", "ע' במדור תורה.")
    s_new = entry("כללי/שבת", "hw", "שבת", "ע' במדור תורה ומצוות.")
    reg = seed([s_old])
    a = webids.assign([s_new], reg, [("ערכים", "כללי")])
    check(a.retired == {"ערכים/שבת": "כללי/שבת"} and a.kept == 1, "renamed section, short: %r" % a.retired)
    a = webids.assign([s_new], reg)
    check(a.retired == {"ערכים/שבת": None}, "no rename given: %r" % a.retired)

    # alias chain: old -> X, X retired with nothing -> old null; X led to Y -> old -> Y
    reg = seed([a1, other])
    step(reg, [renamed, other], "s1")            # אהבה -> האהבה
    step(reg, [other], "s2")                     # האהבה gone
    check(reg.rows["ערכים/אהבה"]["alias"] is None, "chain to nothing: %r" % reg.rows["ערכים/אהבה"]["alias"])
    reg = seed([a1, other])
    step(reg, [renamed, other], "s1")
    again = entry("ערכים/אהבת-עולם", "hw", "אהבת עולם", LONG)
    step(reg, [again, other], "s2")              # האהבה -> אהבת-עולם
    check(reg.rows["ערכים/אהבה"]["alias"] == "ערכים/אהבת-עולם", "chain followed: %r" %
          reg.rows["ערכים/אהבה"]["alias"])

    # front matter left out, then back: every id retired, then all back, no aliases (R5)
    f1 = entry("פתיחה/הקדמה", "n", "", "פתיחה ראשונה של הספר ובה דברי ברכה למחברים ולקוראים כולם")
    f2 = entry("פתיחה/הקדמה", "n", "", "פתיחה שנייה של הספר ובה תולדות המהדורות השונות וסדר הערכים")
    reg = seed([f1, f2, a1])
    step(reg, [a1], "s1")
    a = step(reg, [f1, f2, a1], "s2")
    check(a.ids == ["פתיחה/הקדמה/#1", "פתיחה/הקדמה/#2", "ערכים/אהבה"] and a.how[:2] == ["back", "back"],
          "front back: %r %r" % (a.ids, a.how))
    check(all(reg.rows[i]["alias"] is None for i in a.ids), "front back: aliases cleared")

    # a headword and headless entries sharing a base string (T1): numbered apart
    hd = entry("שמות/ד", "hw", "ד", LONG)
    n1 = entry("שמות/ד", "n", "", LONG2)
    n2 = entry("שמות/ד", "n", "", LONG3)
    reg = seed([hd, n1])
    check(sorted(reg.rows) == ["שמות/ד", "שמות/ד/#1"], "shared base, seed: %r" % sorted(reg.rows))
    a = step(reg, [hd, n2, n1], "s1")
    check(a.ids == ["שמות/ד", "שמות/ד/#2", "שמות/ד/#1"], "shared base: %r" % a.ids)

    # the guard's count: a cross-base alias counts as kept
    check(webids.GUARD == 0.9, "guard 0.9")


def modes():
    M, E = webids.mode, webids.IdsError
    def raises(*a):
        try:
            M(*a)
        except E:
            return True
        return False
    check(M(False, False, False, 100, False) == "none", "mode: another --file -> none")
    check(raises(False, False, True, 100, False), "mode: seed with another --file refused")
    check(M(False, False, True, 100, True) == "seed", "mode: seed")
    check(raises(True, False, True, 100, True), "mode: seed over a registry refused")
    check(raises(False, True, True, 100, True), "mode: seed over a .prev refused")
    check(raises(False, False, True, 30, True), "mode: seed of a slice refused")
    check(raises(False, False, False, 100, True), "mode: no registry, no seed refused")
    check(M(True, False, False, 30, True) == "read", "mode: a slice reads only")
    check(M(True, False, False, 100, True) == "write", "mode: the whole book writes")


# ---- webber.build on made-up pages ------------------------------------------------------------------------------
def pages(entries, extra=()):
    items = []
    for hw, body in list(entries) + list(extra):
        if items:
            items.append(["new_line", "\n\n"])
        if hw:
            items.append(["subject_normal", hw])
        items.append(["definition_normal", " - " + body])
    return [dict(name="מדור בדיקה", items=items, footnotes={}, appear_in_toc=True)]


BOOK = [("אהבה", LONG), ("אהבה", LONG2), ("אהבה", LONG3), ("תורה", "ע' במדור תורה.")]


def build_in(tmp, pgs, ids):
    """webber.build into tmp/webdata, its report kept off the console"""
    import contextlib
    import io
    import webber
    webber.OUT = os.path.join(tmp, "webdata")
    with contextlib.redirect_stdout(io.StringIO()):
        return webber.build(pgs, ids=ids)


def toc_ids(tmp):
    with open(os.path.join(tmp, "webdata", "toc.json"), encoding="utf-8") as f:
        return json.load(f)["ids"]


def builds():
    import webber
    tmp = tempfile.mkdtemp(prefix="milon-ids-")
    try:
        reg = os.path.join(tmp, "web_ids.json")
        live = os.path.join(tmp, "live.json")
        b = build_in(tmp, pages(BOOK), None)
        today = [e["id"] for e in b.entries]
        check(toc_ids(tmp) == "none", "build without a registry: toc says none")
        # a seed refused when the live ids differ
        with open(live, "w", encoding="utf-8") as f:
            json.dump([[i] for i in today[:-1] + ["מדור-בדיקה/אחר"]], f)
        try:
            build_in(tmp, pages(BOOK), dict(mode="seed", path=reg, live=live))
            check(False, "seed with other live ids: refused")
        except webids.IdsError:
            pass
        check(not os.path.exists(reg), "refused seed: no registry written")
        # the seed: today's ids, registered
        with open(live, "w", encoding="utf-8") as f:
            json.dump([[i] for i in today], f)
        b = build_in(tmp, pages(BOOK), dict(mode="seed", path=reg, live=live))
        check([e["id"] for e in b.entries] == today, "seed: today's ids")
        check(os.path.exists(reg) and toc_ids(tmp) == "registered", "seed: registered")
        # an entry inserted before the first אהבה keeps the others' ids
        b = build_in(tmp, pages([("אהבה", "אהבה חדשה שהרב הוסיף לפני כל האחרות במהדורה הזאת של הספר")] + BOOK),
                     dict(mode="write", path=reg))
        got = [e["id"] for e in b.entries]
        check(got[0].endswith("/אהבה~4"), "build: the new entry before them is ~4: %r" % got)
        check(got[1:] == today, "build: the others' ids kept %r" % got)
        check(os.path.exists(os.path.splitext(reg)[0] + ".prev.json"), "save: the previous file kept as .prev")
        with open(os.path.join(tmp, "webdata", "index", "aliases.json"), encoding="utf-8") as f:
            check(json.load(f) == {}, "aliases.json empty: nothing retired")
        # a partial build (T4): retires ~2 in its aliases.json, the registry file unchanged
        with open(reg, encoding="utf-8") as f:
            before = f.read()
        b = build_in(tmp, pages([BOOK[0], BOOK[2], BOOK[3]]), dict(mode="read", path=reg))
        with open(reg, encoding="utf-8") as f:
            check(f.read() == before, "partial: the registry file unchanged")
        with open(os.path.join(tmp, "webdata", "index", "aliases.json"), encoding="utf-8") as f:
            als = json.load(f)
        check(als.get(today[1], "x") is None, "partial: its aliases know its retirement: %r" % als)
        check(toc_ids(tmp) == "partial", "partial: toc says partial")
        # the order of writing (S4): a build that fails after the toc leaves partial and no registry change
        orig = webber.Builder.assign_ids

        def dup(self):
            orig(self)
            self.entries[1]["id"] = self.entries[0]["id"]
        webber.Builder.assign_ids = dup
        try:
            build_in(tmp, pages(BOOK), dict(mode="write", path=reg))
            check(False, "a duplicate id fails the build")
        except AssertionError:
            pass
        finally:
            webber.Builder.assign_ids = orig
        check(toc_ids(tmp) == "partial", "failed build: toc says partial")
        with open(reg, encoding="utf-8") as f:
            check(f.read() == before, "failed build: the registry unchanged")
        # the same ids under any PYTHONHASHSEED (R14)
        outs = []
        for seed_ in ("0", "1"):
            r = subprocess.run([sys.executable, __file__, "--ids-of", reg], capture_output=True,
                               env=dict(os.environ, PYTHONHASHSEED=seed_), cwd=os.getcwd())
            outs.append(r.stdout)
            check(r.returncode == 0, "hash seed %s run: %s" % (seed_, r.stderr[-300:]))
        check(outs[0] == outs[1] and outs[0], "the same ids under PYTHONHASHSEED 0 and 1")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ids_of(reg_path):
    """(a subprocess of builds()): the ids a read-only build gets, as JSON"""
    tmp = tempfile.mkdtemp(prefix="milon-ids-h-")
    try:
        b = build_in(tmp, pages([("אהבה", "עוד אחת")] + BOOK[::-1]), dict(mode="read", path=reg_path))
        print(json.dumps([e["id"] for e in b.entries], ensure_ascii=True))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--ids-of":
        ids_of(sys.argv[2])
        sys.exit(0)
    cases()
    modes()
    builds()
    print("ids_test: %s" % ("%d failed" % len(FAILS) if FAILS else "OK"))
    sys.exit(1 if FAILS else 0)
