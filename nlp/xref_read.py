"""The Hebrew model's reading of every circle (°) word of the book, for the site's build (docs/plan-xref-nlp-build.md).
Reads parser/xref_requests.json (main.py --web writes it: each circle word's paragraph and span), runs DictaBERT on
the words parser/xref_readings.json has no reading for, and saves them there; then main.py --web links with them.
Both files are gitignored (the book's words). From the repo root:
    uv run --directory nlp python xref_read.py            # then: uv run --directory parser src/main.py --web --load dict_100.pkl
    uv run --directory nlp python xref_read.py --prune    # also drop the readings no request holds (the full book only)"""
import argparse
import collections
import json
import os
import sys
import time

from dicta import BATCH, PARSER, REV, Model, reading_of, sha, window

REQUESTS = os.path.join(PARSER, "xref_requests.json")
READINGS = os.path.join(PARSER, "xref_readings.json")
OLD_CACHE = os.path.join(PARSER, "lab", "xref_nlp_cache.json")   # the experiment's, keyed by window + span
FULL_BOOK = 15000


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--prune", action="store_true", help="drop the readings no request holds (the full book only)")
    args = ap.parse_args()
    if not os.path.exists(REQUESTS):
        sys.exit("no %s: run main.py --web first (uv run --directory parser src/main.py --web)" % REQUESTS)
    with open(REQUESTS, encoding="utf-8") as f:
        req = json.load(f)
    words = req["words"]
    if req.get("book") != "full":
        sys.exit("%s is from a slice (%d circle words: a --file or --percent run, or its pickle): build the whole "
                 "book with --web first" % (REQUESTS, len(words)))
    m = Model()
    print("model %s, transformers %s; %d circle words" % (REV[:8], m.version, len(words)))
    try:
        with open(READINGS, encoding="utf-8") as f:
            store = json.load(f)
    except (OSError, ValueError):
        store = {}
    if store.get("_rev") != REV or store.get("_tf") != m.version:
        store = {"_rev": REV, "_tf": m.version, "readings": {}}
    readings = store["readings"]
    try:
        with open(OLD_CACHE, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("_rev") != REV or old.get("_tf") != m.version:
            old = {}
    except (OSError, ValueError):
        old = {}

    memo, jobs, from_old = {}, collections.defaultdict(list), 0
    for key, para, s, e, word in words:
        if key in readings:
            continue
        win, ws, we = window(m, para, s, e, memo)
        v = old.get(sha(win + "|%d:%d" % (ws, we)))
        if v is not None:
            readings[key] = {"prefix": v["prefix"], "lemmas": v["lemmas"]} if isinstance(v, dict) else v
            from_old += 1
        else:
            jobs[win].append((key, ws, we, word))
    todo = sorted(jobs, key=len)
    print("to read: %d words in %d strings (%d taken from the experiment's cache)" % (
        sum(len(v) for v in jobs.values()), len(todo), from_old))
    t0 = time.time()
    for n in range(0, len(todo), BATCH):
        batch = todo[n:n + BATCH]
        for w, out in zip(batch, m.predict(batch)):
            for key, ws, we, word in jobs[w]:
                rd, why = reading_of(out, ws, we, word)
                readings[key] = {"prefix": rd["prefix"], "lemmas": rd["lemmas"]} if rd else why
        if (n // BATCH) % 20 == 19 or n + BATCH >= len(todo):
            save(READINGS, store)
            print("  model: %d of %d strings, %.0f s" % (min(n + BATCH, len(todo)), len(todo), time.time() - t0),
                  flush=True)
    keys = set(k for k, *_ in words)
    stale = [k for k in readings if k not in keys]
    if args.prune:
        if len(words) < FULL_BOOK:
            sys.exit("--prune refused: %d requests, fewer than a whole book's" % len(words))
        for k in stale:
            del readings[k]
        print("pruned %d readings no request holds" % len(stale))
    elif stale:
        print("%d readings no request holds (kept; --prune drops them)" % len(stale))
    save(READINGS, store)
    got = collections.Counter("with" if isinstance(readings.get(k), dict) else readings.get(k, "none")
                              for k in keys)
    print("readings: %s" % dict(got))
    print("now: uv run --directory parser src/main.py --web --load dict_100.pkl")


if __name__ == "__main__":
    main()
