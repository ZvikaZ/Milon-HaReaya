"""Build every synthetic scenario with milonpage and check it; print a table scenario x property.

    uv run python qa/pagetest/run.py [--lab input_tex] [--out lab/pagetest] [--only a,b] [--keep-going]
                                     [--no-ref] [--ref-template DIR] [--ref-from DIR] [--once]
                                     [--mutate a|b|c|relax|widow|widow4|club|clubside|gap0|gapinf|giant|evenright|
                                               giantcols|under|underlast|giantfirst|lfound|endrest|
                                               lines|rest1|first3|oddcut]
                                     [--jobs 4] [--timeout 300] [--check-only]
                                     [--set "\\milonsplitlongfalse" ...]

Run from parser/. The lab (--lab: milon.tex, milonpage.sty, polythumbs.sty; default the committed ones,
input_tex/) is first frozen to <out>_lab/, with every --set line after \\usepackage{milonpage}.
For each scenario: gen.py writes <out>/<name>/content.tex + manifest.json; the frozen files are copied; xelatex runs
twice in <out>/<name> (the first run's milon.lay is kept as milon.lay.run1 for the determinism check P6;
--once builds once and skips P6); the same content is built once more without milonpage in <out>/<name>/ref
for the line-identity check P8. That reference template is the lab's milon.tex with \\usepackage{milonpage}
taken out (written to <out>_ref_template), or --ref-template DIR (milon.tex + polythumbs.sty); --no-ref
skips P8, --ref-from takes the reference builds of an earlier run: DIR/<name>/ref.
--mutate builds a mutated copy of the package/template in <out>/../mut_<x>/ and writes to <out>-mut-<x>:
  a      remove the \\marks\\milon@fnmarks line (round A no longer knows which footnotes a column holds)
  b      \\milonbandmin=27pt -> 5pt
  c      swap the two columns in the re-contribution of round A
  relax  the template's \\milonleading without its final \\relax (the space-eating bug)
  the Rav's answers of 16/11/2026: club (no club rule: P9), clubside (the rule on right-hand pages: P9),
  gap0 / gapinf (\\milonsplitgap 0pt / 1000pt: P10), giant (no text atop a page that carries a long
  footnote's rest: P11), evenright (the right column not stretched where gbal = 1: P3)
  and of 17/11/2026: widow (a paragraph's last line alone wherever TeX cuts: P7), widow4 (atop the left
  column with fewer than four words: P7). Until Nov 2026 widow took \\setnowidow out of the template; the
  package now sets the body's \\widowpenalties itself (\\ifmilonleftwidow)
Exit code 1 if any property fails. Without --keep-going it stops after the first scenario that fails.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check  # noqa: E402
import gen  # noqa: E402


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def xelatex(d, runs, timeout):
    out = []
    for n in range(1, runs + 1):
        t = time.time()
        try:
            with open(d / f"pass{n}.out", "w", encoding="utf-8", errors="replace") as f:
                r = subprocess.run(["xelatex", "-file-line-error", "-max-print-line=300", "-interaction=nonstopmode",
                                    "milon.tex"], cwd=d, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
            out.append(dict(exit=r.returncode, timed_out=False, seconds=time.time() - t, timeout=timeout))
        except subprocess.TimeoutExpired:
            out.append(dict(exit=None, timed_out=True, seconds=time.time() - t, timeout=timeout))
            break
        if n == 1 and (d / "milon.lay").exists() and runs > 1:
            shutil.copy(d / "milon.lay", d / "milon.lay.run1")
    return out


def clean(d):
    for f in d.glob("*"):
        if f.is_file() and f.suffix in (".aux", ".log", ".pdf", ".lay", ".fnl", ".out", ".run1", ".toc", ".json") \
                and f.name != "manifest.json":
            f.unlink()


def freeze(lab, dest, sets):
    """The lab's milon.tex, milonpage.sty and polythumbs.sty copied to dest, which the run then uses: editing
    the package during a run cannot mix two versions. Each --set line goes right after \\usepackage{milonpage}
    (a package switch, e.g. \\milonsplitlongtrue: the variants for the Rav's decisions). dest/FROZEN.txt
    names the package's sha1 and the set lines."""
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("milon.tex", "milonpage.sty", "polythumbs.sty"):
        shutil.copy(lab / name, dest / name)
    tex = (dest / "milon.tex").read_text(encoding="utf-8")
    anchor = "\\usepackage{milonpage}"
    assert tex.count(anchor) == 1, "the template must load milonpage exactly once"
    i = tex.index("\n", tex.index(anchor)) + 1
    tex = tex[:i] + "".join(f"{s}   % variant (run.py --set)\n" for s in sets) + tex[i:]
    with open(dest / "milon.tex", "w", encoding="utf-8", newline="\n") as f:
        f.write(tex)
    digest = hashlib.sha1((dest / "milonpage.sty").read_bytes()).hexdigest()[:10]
    (dest / "FROZEN.txt").write_text(f"milonpage.sty sha1 {digest}\n" + "".join(f"set {s}\n" for s in sets),
                                     encoding="utf-8")
    print(f"testing {lab} (milonpage.sty {digest})" + (f" with {sets}" if sets else ""), flush=True)
    return dest


def ref_template(lab, dest):
    """The lab's template without milonpage (for P8: the package must not change any printed line).
    \\milonfootnote is the package's; without it the footnote is made as it is."""
    dest.mkdir(parents=True, exist_ok=True)
    tex = (lab / "milon.tex").read_text(encoding="utf-8")
    assert tex.count("\\usepackage{milonpage}") == 1, "the template must load milonpage exactly once"
    # (\milonw: texer's marks for the widow rule do nothing there, so P8 also shows they change no line)
    # (\milonsamepage, \milonsamepagedone: the package's, called by milon.tex's headings)
    tex = tex.replace("\\usepackage{milonpage}", "\\newcommand\\milonfootnote[1]{#1}\\newcommand\\milonw[1]{}"
                                                 "\\newcommand\\milonsamepage{}\\newcommand\\milonsamepagedone{}"
                                                 "  % (P8 reference: no milonpage)")
    with open(dest / "milon.tex", "w", encoding="utf-8", newline="\n") as f:
        f.write(tex)
    shutil.copy(lab / "polythumbs.sty", dest / "polythumbs.sty")
    return dest


def mutate(lab, kind, m):
    m.mkdir(parents=True, exist_ok=True)
    for f in ("milon.tex", "milonpage.sty", "polythumbs.sty"):
        shutil.copy(lab / f, m / f)
    sty = (m / "milonpage.sty").read_text(encoding="utf-8")
    tex = (m / "milon.tex").read_text(encoding="utf-8")

    def swap(src, old, new):
        assert src.count(old) == 1, (kind, old, src.count(old))
        return src.replace(old, new)

    if kind == "a":
        sty = swap(sty, "  \\marks\\milon@fnmarks{\\the\\milon@fnid}}", "  }")
    elif kind == "b":
        sty = swap(sty, "\\milonbandmin=27pt", "\\milonbandmin=5pt")
    elif kind == "c":
        sty = swap(sty, "  \\unvbox\\milon@Rgood\n  \\ifvoid\\milon@Lgood\n    \\gdef\\milon@gL{0}%\n  \\else\n"
                        "    \\gdef\\milon@gL{1}%\n    \\penalty-\\milon@penR\n    \\unvbox\\milon@Lgood\n  \\fi\n",
                   "  \\ifvoid\\milon@Lgood\n    \\unvbox\\milon@Rgood\n    \\gdef\\milon@gL{0}%\n  \\else\n"
                   "    \\gdef\\milon@gL{1}%\n    \\unvbox\\milon@Lgood\n    \\penalty-\\milon@penR\n"
                   "    \\unvbox\\milon@Rgood\n  \\fi\n")
    elif kind == "relax":
        tex = swap(tex, "minus 0.1pt\\relax}", "minus 0.1pt}")
    elif kind == "widow":  # question 12: a paragraph's last line alone wherever TeX cuts (atop either column, a page)
        sty = swap(sty, "\\ifnum\\lastpenalty<\\count@ \\global\\milon@widowtrue \\else",
                   "\\ifnum\\lastpenalty<\\count@ \\else")
    elif kind == "widow4":  # question 12 without its four words: any last line atop the left column
        sty = swap(sty, "    \\else\\ifx\\milon@wR\\milon@wzero\n", "    \\else\\iftrue\n")
    # the Rav's answers of 16/11/2026
    elif kind == "club":  # question 5: no club rule
        sty = swap(sty, "\\ifodd\\c@page \\milon@leftpagetrue", "\\iffalse \\milon@leftpagetrue")
    elif kind == "clubside":  # question 5 on the wrong pages (right-hand ones)
        sty = swap(sty, "\\ifodd\\c@page \\milon@leftpagetrue", "\\ifodd\\numexpr\\c@page+1\\relax \\milon@leftpagetrue")
    elif kind == "gap0":  # question 2: split whatever the gap
        sty = swap(sty, "\\milonsplitgap=35pt", "\\milonsplitgap=0pt")
    elif kind == "gapinf":  # question 2: never split
        sty = swap(sty, "\\milonsplitgap=35pt", "\\milonsplitgap=1000pt")
    elif kind == "giant":  # question 3: no text on a page that carries a long footnote's rest
        sty = swap(sty, "\\ifdim\\milon@carry>\\z@ \\milon@jlimit\\milon@fnplaced", "\\ifdim\\milon@carry>\\z@ \\milon@jlimit\\m@ne")
    elif kind == "evenright":  # question 4: the right column not stretched where gbal = 1
        sty = swap(sty, "\\ifmilonevenright \\if1\\milon@ggbal", "\\ifmilonevenright \\iffalse")
    elif kind == "giantcols":  # the columns atop a long footnote never have enough lines: up to a third of the page
        sty = swap(sty, "\\ifdim\\milon@HR<\\milon@gclo \\milon@gotrue \\fi", "\\milon@gotrue")
    elif kind == "under":  # a short page never splits its next footnote under the line of its mark
        sty = swap(sty, "\\if0\\milon@nosplit\\else \\milon@splitunder \\fi", "\\relax")
    elif kind == "underlast":  # ... nor with the right column one line longer, where equal ones never end there
        sty = swap(sty, "\\ifmilon@under \\ifmilon@found\\else \\milon@underlast \\fi\\fi", "\\relax")
    elif kind == "giantfirst":  # a footnote taller than a page split by C/D (filling the columns) before G
        sty = swap(sty, "\\ifmilon@go \\def\\milon@undertried{1}\\milon@splitunder \\fi", "\\relax")
    elif kind == "lines":  # the footnotes' lines never read: cut by their height (the test before Nov 2026)
        sty = swap(sty, "\\milon@lcountedtrue \\fi\\fi\\fi", "\\fi\\fi\\fi")
    elif kind == "rest1":  # a footnote cut where less than its last two lines go on. NOT caught, and need not
        # be: TeX's no-widow rule in the footnote cuts it a line earlier itself, the extra white goes into the
        # band. Whether such a split (vs a short page) is wanted is a question for the Rav (Nov 2026)
        sty = swap(sty, "\\ifdim\\dimen@<\\csname milon@fb@\\the\\milon@jgood\\endcsname\\relax \\milon@splitoktrue",
                   "\\ifdim\\dimen@<\\csname milon@fn@\\the\\milon@jgood\\endcsname\\relax \\milon@splitoktrue")
    elif kind == "first3":  # a footnote cut only where three of its lines fit: refuses the two-line parts
        sty = swap(sty, "\\ifdim\\dimen@<\\csname milon@fa@\\the\\milon@jgood\\endcsname\\relax\\else",
                   "\\ifdim\\dimen@<\\dimexpr\\csname milon@fa@\\the\\milon@jgood\\endcsname+12pt\\relax\\else")
    elif kind == "oddcut":  # a short page grows by a line in each column only (before Nov 2026)
        sty = swap(sty, "  \\if S\\milon@kind\n    \\milon@oddcut\n", "  \\if S\\milon@kind\n")
    elif kind == "lfound":  # \milon@findL's flag shared with \milon@giantcols' again (the state before Nov 2026)
        sty = swap(sty, "\\ifmilon@Lfound \\milon@hi\\z@ \\fi", "\\ifmilon@Lfound \\milon@hi\\z@ \\milon@foundtrue \\fi")
        sty = sty.replace("\\milon@Lfoundtrue \\milon@hLcut\\milon@mid", "\\milon@Lfoundtrue \\milon@foundtrue "
                                                                       "\\milon@hLcut\\milon@mid")
    elif kind == "endrest":  # a footnote rest at the end of an environment always left to LaTeX
        sty = swap(sty, "\\ifdim\\milon@splitto>\\z@ \\gdef\\milon@gclose{2}\\fi", "\\relax")
    else:
        raise SystemExit(f"unknown mutation {kind}")
    for name, text in (("milonpage.sty", sty), ("milon.tex", tex)):
        with open(m / name, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return m


def write_result(d, R):
    (d / "result.json").write_text(json.dumps(dict(status=R.status, details=R.details, info=R.info,
                                                   decisions=R.decisions), ensure_ascii=False, indent=1),
                                   encoding="utf-8")


def build_one(name, lab, out, refdir, ref_from, runs, timeout):
    d = out / name
    if "--check-only" in sys.argv:  # re-check existing builds
        ref = ref_from / name / "ref" if ref_from else d / "ref"
        R = check.check(d, ref)
        write_result(d, R)
        return name, R
    gen.generate(str(out), [name])
    clean(d)
    for f in ("milon.tex", "milonpage.sty", "polythumbs.sty"):
        shutil.copy(lab / f, d / f)
    runs_info = xelatex(d, runs, timeout)
    (d / "build.json").write_text(json.dumps(dict(runs=runs_info)), encoding="utf-8")
    ref = None
    if ref_from:
        ref = ref_from / name / "ref"
    elif refdir:
        ref = d / "ref"
        ref.mkdir(exist_ok=True)
        clean(ref)
        shutil.copy(d / "content.tex", ref / "content.tex")
        for f in ("milon.tex", "polythumbs.sty"):
            shutil.copy(refdir / f, ref / f)
        xelatex(ref, 1, timeout)
    R = check.check(d, ref)
    write_result(d, R)
    return name, R


def main():
    lab = Path(arg("--lab", "input_tex"))
    out = Path(arg("--out", "lab/pagetest"))
    # the reference template comes from the unmutated lab: a mutation must not reach the reference
    if "--no-ref" in sys.argv or "--ref-from" in sys.argv or "--check-only" in sys.argv:
        refdir = None
    elif "--ref-template" in sys.argv:
        refdir = Path(arg("--ref-template"))
    else:
        refdir = ref_template(lab, out.parent / f"{out.name}_ref_template")
    sets = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--set"]
    if "--check-only" not in sys.argv:
        lab = freeze(lab, out.parent / f"{out.name}_lab", sets)
    kind = arg("--mutate")
    if kind:
        lab = mutate(lab, kind, out.parent / f"mut_{kind}")
        out = Path(str(out) + f"-mut-{kind}")
    out.mkdir(parents=True, exist_ok=True)
    names = arg("--only", "").split(",") if "--only" in sys.argv else list(gen.SCENARIOS)
    ref_from = Path(arg("--ref-from")) if "--ref-from" in sys.argv else None
    runs = 1 if "--once" in sys.argv else 2
    timeout = int(arg("--timeout", "300"))
    keep = "--keep-going" in sys.argv
    jobs = int(arg("--jobs", "4"))
    results = {}
    with ThreadPoolExecutor(jobs) as ex:
        futs = [ex.submit(build_one, n, lab, out, refdir, ref_from, runs, timeout) for n in names]
        for fu in futs:
            name, R = fu.result()
            results[name] = R
            print(f"{name:12} " + " ".join(f"{p}:{R.status[p]}" for p in check.PROPS), flush=True)
            if not keep and "FAIL" in R.status.values():
                print("stopping at the first failing scenario (use --keep-going)")
                for f in futs:
                    f.cancel()
                break
    print()
    print(f"{'scenario':12} " + " ".join(f"{p:5}" for p in check.PROPS) + "  findings  for-the-Rav")
    for name, R in results.items():
        n = sum(len(R.details[p]) for p in check.PROPS)
        print(f"{name:12} " + " ".join(f"{R.status[p]:5}" for p in check.PROPS) + f"  {n:<8}  {len(R.decisions)}")
    print(f"\ndetails: {out}/<scenario>/result.json, or: uv run python qa/pagetest/check.py {out}/<scenario>")
    sys.exit(1 if any("FAIL" in R.status.values() for R in results.values()) else 0)


if __name__ == "__main__":
    main()
