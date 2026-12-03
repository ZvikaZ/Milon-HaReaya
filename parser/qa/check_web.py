"""All the web book's checks in one command (docs/site-tests.md, "The runner").

    uv run python qa/check_web.py [--no-e2e] [--no-build]

Run from parser/. One PASS/FAIL/SKIP line per step; exit code 1 if any fails. Each step's full output:
output/check_web.log. The steps (each its own process, with its own working directory):

    web data        qa/web_check.py on parser/webdata (the full book: with the ceiling of qa/xref_unlinked.txt)
    ids             qa/ids_test.py: the stable ids' rules (F7), on made-up entries in temporary folders
    book text      qa/text_guard.py: no tracked file holds the book's text (beyond the allowed samples)
    types           tsc on the site
    engine          the site's Vitest suite (layers 2-3), on the spec book's fixtures and the full book's data
    build           vite build into site/dist (the deploy's build), unless --no-build
    size            site/dist: JS and CSS within their gzip budgets, no report.txt among the data
    browsers        the site's Playwright suite (layer 4), unless --no-e2e; SKIP while there is none

A step SKIPs (exit 3) where what it needs isn't there: no parser/webdata, debug.json not the full book. Before a
deploy, all must PASS on the full book.

    uv run python qa/check_web.py --size DIST     only the size step, on a build folder
"""
import argparse
import gzip
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import List, Optional

LOG = os.path.join("output", "check_web.log")
SITE = os.path.join("..", "site")
SKIP = 3
JS_GZ, CSS_GZ = 100 * 1024, 20 * 1024     # the budgets of docs/site-tests.md (layer 4, "Budgets")


@dataclass
class Step:
    name: str
    cmd: List[str]
    cwd: Optional[str] = None
    skip: str = ""          # a reason not to run it
    code: Optional[int] = None
    secs: float = 0.0
    out: str = ""

    @property
    def mark(self) -> str:
        return "PASS" if self.code == 0 else "SKIP" if self.code == SKIP else "FAIL"


def run(step: Step) -> Step:
    if step.skip:
        step.code, step.out = SKIP, "SKIP: " + step.skip
        return step
    start = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", FORCE_COLOR="0", NO_COLOR="1")
    try:
        p = subprocess.run(step.cmd, cwd=step.cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        step.code, step.out = p.returncode, p.stdout.decode("utf-8", errors="replace")
    except OSError as e:
        step.code, step.out = 1, "could not run %s: %s" % (step.cmd[0], e)
    step.secs = time.time() - start
    return step


def summary(out: str) -> str:
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not lines:
        return "no errors"
    for key in ("SKIP", "FINDINGS", "FAILED", "Tests ", "OK", "budget"):
        hit = [ln for ln in lines if ln.startswith(key) or (key == "Tests " and ln.startswith("Tests"))]
        if hit:
            return hit[-1][:150]
    return lines[-1][:150] if lines else ""


def size_check(dist: str) -> int:
    """the size step: JS and CSS gzipped within budget, no webber report among the data"""
    if not os.path.isdir(os.path.join(dist, "assets")):
        print("SKIP: no build in %s" % dist)
        return SKIP
    tot = {"js": 0, "css": 0}
    for f in os.listdir(os.path.join(dist, "assets")):
        ext = f.rsplit(".", 1)[-1]
        if ext in tot:
            with open(os.path.join(dist, "assets", f), "rb") as fh:
                tot[ext] += len(gzip.compress(fh.read()))
    bad = []
    if tot["js"] > JS_GZ:
        bad.append("JS %d bytes gzipped, over %d" % (tot["js"], JS_GZ))
    if tot["css"] > CSS_GZ:
        bad.append("CSS %d bytes gzipped, over %d" % (tot["css"], CSS_GZ))
    for root, _, files in os.walk(dist):
        for f in files:
            if f == "report.txt":
                bad.append("%s: webber's report (it quotes the book) must not ship" % os.path.join(root, f))
    for b in bad:
        print("FAIL:", b)
    print("budget: JS %.1f KB of %d, CSS %.1f KB of %d (gzip)%s" % (
        tot["js"] / 1024, JS_GZ // 1024, tot["css"] / 1024, CSS_GZ // 1024, "" if bad else "; OK"))
    return 1 if bad else 0


def has_script(name: str) -> bool:
    with open(os.path.join(SITE, "package.json"), encoding="utf-8") as f:
        return name in json.load(f).get("scripts", {})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-e2e", action="store_true", help="skip the browsers (Playwright)")
    ap.add_argument("--no-build", action="store_true", help="check the build already in site/dist")
    ap.add_argument("--size", metavar="DIST", help="only the size step, on this build folder")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    if args.size:
        return size_check(args.size)

    py = sys.executable
    npm = shutil.which("npm") or "npm"
    me = os.path.abspath(__file__)
    steps = [Step("web data", [py, "qa/web_check.py", "--xref-ceiling", "qa/xref_unlinked.txt"],
                  skip="" if os.path.exists(os.path.join("webdata", "toc.json"))
                  else "no parser/webdata (uv run src/main.py --web)")]
    steps += [
        Step("ids", [py, "qa/ids_test.py"]),
        Step("xref model", [py, "qa/xref_nlp_test.py"]),
        Step("book text", [py, "qa/text_guard.py"]),
        Step("types", [npm, "exec", "--", "tsc", "--noEmit"], cwd=SITE),
        Step("engine", [npm, "test"], cwd=SITE),
    ]
    if not args.no_build:
        steps.append(Step("build", [npm, "run", "build"], cwd=SITE))
    steps.append(Step("size", [py, me, "--size", os.path.join(SITE, "dist")]))
    steps.append(Step("browsers", [npm, "run", "e2e"], cwd=SITE,
                      skip="--no-e2e" if args.no_e2e
                      else "" if has_script("e2e") else "no e2e script in site/package.json yet (layer 4)"))

    t0 = time.time()
    done = []
    for step in steps:
        run(step)
        done.append(step)
        print("  %s  %-10s %5.0fs  %s" % (step.mark, step.name, step.secs, summary(step.out)), flush=True)
        if step.name == "build" and step.mark == "FAIL":
            break
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as f:
        for s in done:
            f.write("===== %s: %s (exit %s, %.0fs)\n$ %s\n%s\n" % (s.name, s.mark, s.code, s.secs, " ".join(s.cmd), s.out))
    bad = [s.name for s in done if s.mark == "FAIL"]
    skipped = [s.name for s in done if s.mark == "SKIP"]
    print("%s%s  (%.1f min; full output in %s)" % (
        "ALL PASS" if not bad else "FAILED: " + ", ".join(bad),
        "; skipped: " + ", ".join(skipped) if skipped else "", (time.time() - t0) / 60, LOG))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
