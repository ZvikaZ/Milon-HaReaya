"""The circle (°) links with a Hebrew model choosing among the rules' candidates: the experiment of
docs/plan-xref-nlp.md. Builds the site's links twice, as main.py --web builds them (A: as now; B: DictaBERT's
reading of each circle word in its sentence deciding a prefix and preferring its lemma), and lists every link that
changes. Writes nothing the site reads: the report and the model's cache go to parser/lab/ (gitignored: they hold
the book's words). From the repo root:
    uv run --directory nlp python xref_experiment.py --gate     # the model's prefix reading on known cases first
    uv run --directory nlp python xref_experiment.py            # the whole book"""
import argparse
import collections
import copy
import csv
import hashlib
import html
import itertools
import json
import os
import pickle
import re
import sys
import time

os.environ["HF_HUB_OFFLINE"] = "1"          # the model is in the cache; nothing goes out (plan: security)
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
REPO, REV = "dicta-il/dictabert-joint", "7b1256fc0846e22d1af431eae299e2dcecee2778"
HERE = os.path.dirname(os.path.abspath(__file__))
PARSER = os.path.join(HERE, "..", "parser")
os.chdir(PARSER)                             # webber reads its CSVs from parser/
sys.path.insert(0, os.path.join(PARSER, "src"))
sys.stdout.reconfigure(encoding="utf-8")
import webber  # noqa: E402  (standard library only: the parser's venv isn't needed)

PKL, IDS, FRONT = "dict_100.pkl", "web_ids.json", "debug_front.json"
CACHE, REPORT = "lab/xref_nlp_cache.json", "lab/xref_nlp_report.html"
MAX_PIECES = 400                             # wordpieces sent at once (the model reads at most 512, cuts silently)
BATCH = 8                                    # 16 ran out of memory near the end (the longest strings), 26/11

# the gate (plan): the first word's prefix letters as the word means it in Hebrew ("" = none). הודאות is left out:
# both readings (הודאות, ה+ודאות) are Hebrew.
GATE = {
    "וחסון": "ו", "ועידון": "ו", "ואידיאלית": "ו", "ואדונו": "ו", "ויתוקנו": "ו", "וסבת": "ו", "ומת": "ו",
    "בהויה": "ב", "באורה": "ב", "בתם": "ב", "בים־הגדול": "ב", "בתהו": "ב",
    "העיוורת": "ה", "האציליות": "ה", "הימני": "ה", "הודאיות": "ה",
    "שמשה": "ש", "לבנים": "ל", "לשמות": "ל",
    "שרשה": "", "שכלי": "", "לבושה": "", "כבישה": "", "מתקן": "", "שבעת־הימים": "",
}
GATE_PASS = 0.9


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def clean(s):
    return webber.strip_marks(s).replace("°", "")


def load_pages():
    with open(PKL, "rb") as f:
        raw = f.read()
    pages = pickle.loads(raw)
    with open(FRONT, encoding="utf-8") as f:
        front = json.load(f)["pages"]
    for p in front:              # JSON made the footnotes' keys strings; front.py and webber.rel() use ints (R2.3)
        p["footnotes"] = {int(k): v for k, v in p.get("footnotes", {}).items()}
    return front + pages, hashlib.sha256(raw).hexdigest()


class Recorder:
    """Hooks a Builder: every circle word linkify finds, in build order, with its paragraph as printed (bidi marks
    and ° off) and its span there; in B, the model's reading for loose_keys."""

    def __init__(self, b, readings=None, expect=None):
        self.b, self.readings, self.expect = b, readings, expect
        self.recs, self.queue, self.note = [], [], None
        self.ptr = {}
        real_link, real_res, real_note = b.linkify, b.resolve, b.note_html

        def note_html(pi, rel, cur):
            prev = self.note
            self.note = (pi, rel)
            try:
                return real_note(pi, rel, cur)
            finally:
                self.note = prev

        def linkify(text, cur):
            para, off = self.place(text, cur)
            for m in b.CIRC.finditer(text):
                w = m.group(0)
                k = next((i for i, ch in enumerate(w) if ch.isalpha()), None)
                if k is None:
                    continue
                word = w[k:-1]
                if para is None:
                    self.queue.append((word, None, 0, 0))
                else:
                    s = off + len(clean(text[:m.start() + k]))
                    self.queue.append((word, para, s, s + len(clean(word))))
            return real_link(text, cur)

        def resolve(word, before, cur):
            qw, para, s, e = self.queue.pop(0)
            assert qw == word, (qw, word)
            i = len(self.recs)
            if self.expect is not None:
                assert self.expect[i]["word"] == word and self.expect[i]["entry"] == cur["id"], (i, word)
            b._reading = self.readings.get(i) if self.readings is not None else None
            b._dec = set()
            r, rule = real_res(word, before, cur)
            self.recs.append(dict(word=word, entry=cur["id"], para=para, s=s, e=e, rule=rule, dec=b._dec,
                                  target=b.entries[r]["id"] if r is not None else None))
            b._reading = None
            return r, rule

        b.note_html, b.linkify, b.resolve = note_html, linkify, resolve

    def place(self, text, cur):
        """the paragraph holding this text (an entry's items, or the open note's content, between line breaks)
        and where the text starts in it"""
        if self.note is not None:
            pi, rel = self.note
            items = [(c["style"], c["text"]) for c in self.b.pages[pi]["footnotes"][rel]["content"]]
            key = ("n", pi, rel)
        else:
            items = cur["items"]
            key = ("e", cur["idx"])
        start = self.ptr.get(key, 0)
        for i in range(start, len(items)):
            t, v = items[i]
            if v == text and t != "new_line" and t not in webber.FOOT:
                self.ptr[key] = i + 1
                break
        else:
            return None, 0
        lo = i
        while lo > 0 and items[lo - 1][0] != "new_line":
            lo -= 1
        hi = i
        while hi + 1 < len(items) and items[hi + 1][0] != "new_line":
            hi += 1
        para, off = [], 0
        for j in range(lo, hi + 1):
            t, v = items[j]
            if t in webber.FOOT:
                continue
            if j == i:
                off = sum(len(x) for x in para)
            para.append(clean(v))
        return "".join(para), off


def fold(t):
    return webber.skeleton(t) or t


ORIG_LOOSE_KEYS = webber.Builder.loose_keys
LATE = 100    # the cost of a form the model's reading speaks against: after every allowed form, never dropped
#               (an allowed form costs at most 3 a word: 3, as at first, also caught "article off + inflection")


def loose_keys_b(self, toks, exact=False, frozen=()):
    """webber's loose_keys, the model's reading of the word (self._reading) reordering, never removing, its forms
    (version 2, 26/11: version 1 dropped the forms against the model and lost 308 links, nearly all good ones:
    בירושלים, בטל־חיים, באמת, read by the model as one word or an adverb):
    - the model reads no prefix on the first word: its prefix forms go after the inflected ones;
    - it reads prefix X: the forms that take off X, or X and the article (ב+הגודל → גודל), cost 1, the other prefix
      forms and the word as written (only tried shortened) go last;
    - its lemma (ו/י folded) chooses among the forms only where no form the rules reach without undoing an
      inflection (as written, a prefix or the article off) is a headword: version 1 took גבור for בגבורה, חכם for
      בחכמים, though גבורה and חכמים are headwords.
    Used by every loose loop of resolve() (as written, +spelling, shortened)."""
    rd = getattr(self, "_reading", None)
    pre = rd["prefix"] if rd else None
    forms = []
    for j, t in enumerate(toks):
        f = [(t, 0, None)]
        if t in frozen:
            forms.append(f)
            continue
        if j == 0:
            if pre and pre != "ה":      # a headword may hold the article (הרשעה, xref_cases.csv), hardly a ב/ל/ו
                f = [(t, LATE, None)]
            for v in webber.variants(t):
                c = 1
                if pre == "":
                    c = LATE
                elif pre and t not in (pre + v, pre + "ה" + v):
                    c = LATE
                f.append((v, c, "prefix"))
        elif t.startswith("ה") and len(t) >= 4:
            f.append((t[1:], 1, "article"))
        f += [(m, c + 2, "inflection") for (b, c, _) in list(f) for m in self.lemmas(b)]
        forms.append(f[:16])
    combos = []
    for combo in itertools.islice(itertools.product(*forms), 1500):
        cost = sum(c for _, c, _ in combo)
        if not exact and all(x == t for (x, _, _), t in zip(combo, toks)):
            continue
        rules = sorted(set(r for _, _, r in combo if r))
        combos.append((cost, " ".join(x for x, _, _ in combo), "+".join(rules) or "exact"))
    combos.sort(key=lambda x: x[0])
    seen, out = set(), []
    for cost, key, rule in combos:
        if key not in seen:
            seen.add(key)
            out.append((key, rule, cost))
    if pre is not None and not (toks and toks[0] in frozen):
        base = ORIG_LOOSE_KEYS(self, toks, exact=exact, frozen=frozen)
        if [k for k, _ in base] != [k for k, _, _ in out]:
            self._dec.add("prefix")
    lem = rd["lemmas"] if rd else None
    if lem and any(x is not None for x in lem[:len(toks)]):
        def hits(key):
            kt = key.split()
            pairs = [(kt[j], lem[j]) for j in range(min(len(kt), len(lem))) if lem[j] is not None]
            return pairs and all(fold(a) == fold(b) for a, b in pairs) and key in self.hwmap
        surface = any(k in self.hwmap and "inflection" not in r and c < LATE for k, r, c in out)
        # only forms the model's own prefix reading allows: for שכלי it reads no prefix but gives the lemma כלי
        first = [x for x in out if hits(x[0]) and x[2] < LATE]
        if first and not surface:
            if first[0] != out[0]:
                self._dec.add("lemma")
            out = first + [x for x in out if x not in first]
    return [(k, r) for k, r, _ in out]


def build(pages, ids_hash, readings=None, expect=None):
    if readings is not None:
        webber.Builder.loose_keys = loose_keys_b
    b = webber.Builder(copy.deepcopy(pages), dict(mode="read", path=IDS, live=None))
    rec = Recorder(b, readings, expect)
    b.pass1()
    b.pass2()
    assert not rec.queue, "circle words left unresolved in the queue: %d" % len(rec.queue)
    assert file_hash(IDS) == ids_hash, "the registry changed"
    return rec.recs


def file_hash(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---- the model ----------------------------------------------------------------------------------------------------
class Model:
    def __init__(self):
        import torch
        import transformers
        from transformers import AutoModel, AutoTokenizer
        self.torch = torch
        self.version = transformers.__version__
        self.tok = AutoTokenizer.from_pretrained(REPO, revision=REV)
        self.model = AutoModel.from_pretrained(REPO, revision=REV, code_revision=REV, trust_remote_code=True,
                                               use_safetensors=True, do_syntax=False, do_ner=False)
        self.model.eval()

    def pieces(self, s):
        return len(self.tok(s)["input_ids"])

    def predict(self, sents):
        with self.torch.no_grad():
            return self.model.predict(sents, self.tok, compute_syntax_mst=None, output_style="json")


def window(m, para, s, e, memo):
    """the string sent for the word at para[s:e], and the span in it: the whole paragraph when it fits, else whole
    words around the word, at most MAX_PIECES wordpieces (R2.2)"""
    if para not in memo:
        memo[para] = m.pieces(para) <= MAX_PIECES
    if memo[para]:
        return para, s, e
    w = 1500
    while True:
        a, b = max(0, s - w), min(len(para), e + w)
        if a > 0:
            sp = para.find(" ", a)
            a = sp + 1 if 0 <= sp < s else a
        if b < len(para):
            sp = para.rfind(" ", e, b)
            b = sp if sp >= e else b
        win = para[a:b]
        if m.pieces(win) <= MAX_PIECES or w < 40:
            return win, s - a, e - a
        w = int(w * 0.75)


def reading_of(out, s, e, word):
    """the model's reading of the word at [s, e) of the string it read: the first word's prefix letters (None: no
    decision) and each word's lemma (None: no information), aligned with webber.normalize(word); or a reason"""
    toks = [t for t in out["tokens"] if t["offsets"]["end"] > s and t["offsets"]["start"] < e]
    if not toks or toks[0]["offsets"]["start"] != s or toks[-1]["offsets"]["end"] != e:
        return None, "unmapped"
    norm = webber.normalize(word)
    words = [t for t in toks if any(ch.isalpha() for ch in t["token"])]
    if [webber.normalize(t["token"]) for t in words] != [[x] for x in norm]:
        return None, "misaligned"
    lemmas = []
    for t, n in zip(words, norm):
        lx = webber.normalize(t.get("lex") or "")
        lemmas.append(None if t.get("lex") in (None, "[BLANK]") or len(lx) != 1 or lx[0] == n else lx[0])
    seg = words[0].get("seg") or [words[0]["token"]]
    if len(seg) > 1:
        p = "".join(webber.normalize(seg[0]))
        rest = "".join(webber.normalize(seg[1]))
        prefix = p if p + rest == norm[0] else None
    else:
        prefix = ""
    return dict(prefix=prefix, lemmas=lemmas, seg=seg, lex=[t.get("lex") for t in words]), None


def read_all(m, recs, idx):
    """the model's reading of recs[i] for i in idx: {i: reading}, and the counts of words without one"""
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    if cache.get("_rev") != REV or cache.get("_tf") != m.version:
        cache = {"_rev": REV, "_tf": m.version}
    memo, jobs = {}, collections.defaultdict(list)
    for i in idx:
        r = recs[i]
        if r["para"] is None:
            continue
        win, s, e = window(m, r["para"], r["s"], r["e"], memo)
        jobs[win].append((i, s, e))
    todo = [w for w, js in jobs.items() if any(sha(w + "|%d:%d" % (s, e)) not in cache for _, s, e in js)]
    todo.sort(key=len)
    t0 = time.time()
    for n in range(0, len(todo), BATCH):
        batch = todo[n:n + BATCH]
        for w, out in zip(batch, m.predict(batch)):
            for i, s, e in jobs[w]:
                rd, why = reading_of(out, s, e, recs[i]["word"])
                cache[sha(w + "|%d:%d" % (s, e))] = rd if rd else why
        if (n // BATCH) % 20 == 19 or n + BATCH >= len(todo):
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
            done = min(n + BATCH, len(todo))
            print("  model: %d of %d strings, %.0f s" % (done, len(todo), time.time() - t0), flush=True)
    out, why = {}, collections.Counter()
    for w, js in jobs.items():
        for i, s, e in js:
            v = cache[sha(w + "|%d:%d" % (s, e))]
            if isinstance(v, dict):
                out[i] = v
            else:
                why[v] += 1
    why["no paragraph"] = sum(1 for i in idx if recs[i]["para"] is None)
    return out, why


# ---- the report ---------------------------------------------------------------------------------------------------
def snippet(r):
    if r["para"] is None:
        return html.escape(r["word"])
    p, s, e = r["para"], r["s"], r["e"]
    a, b = max(0, s - 140), min(len(p), e + 140)
    return "%s%s<mark>%s</mark>%s%s" % ("…" if a else "", html.escape(p[a:s]), html.escape(p[s:e]),
                                        html.escape(p[e:b]), "…" if b < len(p) else "")


def group(a, b):
    if b["target"] is None:
        return "now unlinked"
    if a["target"] is None:
        return "now linked"
    return "the lemma decided" if "lemma" in b["dec"] else "the prefix decided"


def report(A, B, R, why, cases):
    rows = [(group(a, b), i) for i, (a, b) in enumerate(zip(A, B)) if a["target"] != b["target"]]
    first = [x for x in rows if A[x[1]]["word"] == "שכלי"]
    rows = first + sorted([x for x in rows if x not in first], key=lambda x: (x[0], A[x[1]]["word"]))
    counts = collections.Counter(g for g, _ in rows)
    out = ['<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><title>Circle links: the model'
           '</title><style>body{font:15px/1.6 "Times New Roman",serif;margin:24px;max-width:1100px}'
           'table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccc;padding:6px;'
           'vertical-align:top;text-align:right}mark{background:#ffe58a}.old{color:#a33}.new{color:#2a6}'
           '.m{font:12px monospace;color:#555;direction:ltr;text-align:left}</style></head><body>',
           "<h1>קישורי העיגולון: מה המודל משנה</h1>",
           "<p>%d of %d circle words link elsewhere with the model: %s. The model's reading: %d words; none for %s."
           "</p>" % (len(rows), len(A), ", ".join("%s %d" % kv for kv in counts.most_common()), len(R),
                     ", ".join("%s %d" % kv for kv in why.most_common()) or "-"),
           "<p>%s</p>" % html.escape(cases),
           "<table><tr><th>#</th><th>group</th><th>entry</th><th>sentence</th><th>now</th><th>with the model</th>"
           "<th>model</th></tr>"]
    for n, (g, i) in enumerate(rows, 1):
        a, b, rd = A[i], B[i], R.get(i, {})
        out.append("<tr><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td class=old>%s<br><small>%s</small></td>"
                   "<td class=new>%s<br><small>%s</small></td><td class=m>seg %s<br>lex %s</td></tr>" % (
                       n, g, html.escape(a["entry"]), snippet(a), html.escape(a["target"] or "—"),
                       html.escape(a["rule"] or ""), html.escape(b["target"] or "—"), html.escape(b["rule"] or ""),
                       html.escape(json.dumps(rd.get("seg"), ensure_ascii=False)),
                       html.escape(json.dumps(rd.get("lex"), ensure_ascii=False))))
    out.append("</table></body></html>")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return counts, len(rows)


def check_cases(B):
    """qa/xref_cases.csv in build B: a case whose entry or word isn't there fails (R1.3)"""
    by = collections.defaultdict(list)
    for r in B:
        by[(r["entry"], r["word"])].append(r["target"])
    ok, bad = 0, []
    with open("qa/xref_cases.csv", encoding="utf-8") as f:
        for c in csv.DictReader(f):
            got = by.get((c["entry"], c["word"]))
            want = None if c["target"] == "-" else c["target"]
            if not got or any(t != want for t in got):
                bad.append("%s %s: %s, should be %s" % (c["entry"], c["word"], got, want))
            else:
                ok += 1
    return ok, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true", help="only the model's prefix reading on the known cases")
    args = ap.parse_args()
    pages, pkl_hash = load_pages()
    print("pages: %d (%s sha256 %s…)" % (len(pages), PKL, pkl_hash[:12]))
    ids_hash = file_hash(IDS)
    t0 = time.time()
    A = build(pages, ids_hash)
    print("build A: %d circle words, %d linked, %d without a paragraph, %.0f s" % (
        len(A), sum(1 for r in A if r["target"]), sum(1 for r in A if r["para"] is None), time.time() - t0))
    if len(A) < 15000:       # the book has ~17.9k: a --percent or --file run's pickle
        sys.exit("%s holds %d circle words: a slice or another --file run; build the whole book first" % (PKL, len(A)))
    m = Model()
    print("model %s @ %s, transformers %s" % (REPO, REV[:8], m.version))
    if args.gate:
        idx = [i for i, r in enumerate(A) if r["word"] in GATE]
        R, why = read_all(m, A, idx)
        right = 0
        for i in idx:
            rd, want = R.get(i), GATE[A[i]["word"]]
            got = rd["prefix"] if rd else None
            right += got == want
            print("  %s %-14s want %-3r model %-5r seg %s lex %s" % (
                "ok " if got == want else "BAD", A[i]["word"], want, got,
                json.dumps(rd["seg"], ensure_ascii=False) if rd else "-",
                json.dumps(rd["lex"], ensure_ascii=False) if rd else "-"))
        share = right / len(idx) if idx else 0
        print("gate: %d of %d right (%.0f%%; needs %.0f%%), no reading: %s" % (
            right, len(idx), 100 * share, 100 * GATE_PASS, dict(why)))
        sys.exit(0 if share >= GATE_PASS else 1)
    R, why = read_all(m, A, range(len(A)))
    B = build(pages, ids_hash, readings=R, expect=A)
    ok, bad = check_cases(B)
    cases = "qa/xref_cases.csv with the model: %d pass, %d fail%s" % (ok, len(bad), (": " + "; ".join(bad)) if bad else "")
    counts, n = report(A, B, R, why, cases)
    print("changed links: %d (%s)" % (n, dict(counts)))
    print(cases)
    print("report:", os.path.abspath(REPORT))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
