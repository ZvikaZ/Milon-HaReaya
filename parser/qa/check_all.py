"""Every check in one command: build, run all the checks on the build, one line each.

    uv run python qa/check_all.py                 the spec, then the whole book, then the checks
    uv run python qa/check_all.py --percent 20    a slice of the book instead of the whole
    uv run python qa/check_all.py --no-build      only the book's checks, on the build already in tex/ (give the
                                                  --percent it was built with; the spec is skipped, since its
                                                  build would replace tex/)
    uv run python qa/check_all.py --pagetest      also milonpage.sty's own suite (qa/pagetest/run.py): after any
                                                  change to the package or the template's spacing
    --jobs N                                      how many checks run side by side (default 3)
    uv run python qa/check_all.py --web           then the web book's checks too (qa/check_web.py: its data,
                                                  the book-text guard, the site's tests and build)

Exit code 1 if anything fails. Each step's full output: output/check_all.log.

The steps (each is documented in its own file; see also parser/CLAUDE.md, "Verifying changes"):
    docx reader     qa/docx_reader_test.py: python-docx is the venv's, a Word page break reads as a line break (also
                    with --no-build)
    front units     qa/front_units_test.py: the editor's page markers, the index's PDF (the Rav's own when there)
    parts units     qa/parts_test.py: the appendices' part titles, also a title Word sets over two paragraphs
    spec            src/main.py --pdf --file dict_check.docx, then qa/check_spec.py: the parser's bug cases
    spec text       qa/text_oracle.py --docx dict_check.docx: the spec's text printed whole, in Word's order
    book            src/main.py --pdf [--percent N]
    text            qa/text_oracle.py: every word, number and mark Word shows is printed, in its order
    lost text       qa/check_content.py: every DOCX paragraph intact in debug.json
    page cutting    qa/pagetest/check.py tex: footnotes on their mark's page, even columns, the Rav's rules on
                    long footnotes, ... (P2, P6, P7, P8 and P9 are skipped on the book: they need the synthetic
                    scenarios of --pagetest)
    layout rules    qa/rules.py tex: the rules distilled from the Rav's notes
    line breaks     qa/structure_oracle.py: line breaks, blank lines, widows, clubs at a left-hand page's foot (and
                    in the footnotes), against the DOCX
    page numbers    qa/header_sides.py: the page number and the thumb on the outer edge
    thumbs          qa/thumbs.py: every thumb's text inside its tab, 5mm from the paper's edge
    volumes         qa/volumes.py: the cut into milon-1.pdf and milon-2.pdf, volume 2's first pages, its tabs
    front           qa/front_print.py: פתיחה's pages after volume 1's title page (text, Word's pages, contents)
    index           qa/index_check.py: every line of מפתח הערכים's DOCX printed whole in its PDF
    word look       qa/word_oracle.py: every word's font, size and weight against Word
    footnote bold   qa/word_oracle.py --footnotes: the footnotes' weight against Word
    note refs       qa/footnote_refs.py: every footnote cross reference prints its note's number in the book
    sanity          qa/sanity.py: the build log, no line opening with a closing mark, every ◊ at one size; and
                    the DOCX's slips for the Rav (spaces beside marks, unpaired brackets, ...), which don't fail
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, List, Optional

DOCX = "מילון הראיה.docx"
LOG = os.path.join("output", "check_all.log")


@dataclass
class Step:
    name: str
    cmd: List[str]
    summary: Callable[[str], str]
    code: Optional[int] = None
    secs: float = 0.0
    out: str = ""

    @property
    def ok(self) -> bool:
        return self.code == 0


def last_line(pattern: str) -> Callable[[str], str]:
    """The summary: the last output line that matches."""
    def pick(out: str) -> str:
        lines = [ln.strip() for ln in out.splitlines() if re.search(pattern, ln)]
        return lines[-1] if lines else (out.strip().splitlines() or [""])[-1]
    return pick


def layout_rules(out: str) -> str:
    line = last_line(r"body pages")(out)
    m = re.search(r"(\d+) body pages, (\d+) findings", line)
    ok = sum(int(n) for n in re.findall(r"(\d+) accepted", line))
    return f"{m.group(1)} body pages, {m.group(2)} findings; {ok} accepted by milon.lay" if m else line


def page_cutting(out: str) -> str:
    st = re.findall(r"^(P\d) (PASS|FAIL|SKIP)", out, re.M)
    groups = {s: [p for p, s2 in st if s2 == s] for s in ("FAIL", "PASS", "SKIP")}
    text = "; ".join(f"{s} {' '.join(ps)}" for s, ps in groups.items() if ps)
    m = re.search(r"for the Rav's decision \((\d+)\)", out)
    return text + (f"; {m.group(1)} pages for the Rav's decision" if m else "")


def sanity(out: str) -> str:
    rav = re.findall(r"^  (\w+): (\d+)\s*$", out, re.M)  # (\s*: the output's lines end in \r\n)
    return last_line(r"print rules broken")(out) + "; for the Rav: " + ", ".join(f"{n} {w}" for w, n in rav)


def pagetest_suite(out: str) -> str:
    rows = re.findall(r"^(\S+)\s+((?:(?:PASS|FAIL|SKIP)\s+)+)\d", out, re.M)
    bad = [name for name, st in rows if "FAIL" in st]
    return f"{len(rows)} scenarios, {len(bad)} failing" + (f": {' '.join(bad)}" if bad else "")


def run(step: Step) -> Step:
    start = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run(step.cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    step.code, step.secs = p.returncode, time.time() - start
    step.out = p.stdout.decode("utf-8", errors="replace")
    return step


def report(step: Step) -> None:
    mark = "PASS" if step.ok else "FAIL"
    print(f"  {mark}  {step.name:14} {step.secs:5.0f}s  {step.summary(step.out)}", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--pagetest", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--web", action="store_true", help="then the web book's checks too (qa/check_web.py)")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    py, pct = sys.executable, str(args.percent)
    done: List[Step] = []
    t0 = time.time()

    reader = Step("docx reader", [py, "qa/docx_reader_test.py"], last_line(r"docx reader"))  # also with --no-build
    print(f"  ....  {reader.name}", flush=True)
    done.append(run(reader))
    report(reader)
    units = Step("front units", [py, "qa/front_units_test.py"], last_line(r"front units"))  # also with --no-build
    print(f"  ....  {units.name}", flush=True)
    done.append(run(units))
    report(units)
    parts_units = Step("parts units", [py, "qa/parts_test.py"], last_line(r"parts:"))  # also with --no-build
    print(f"  ....  {parts_units.name}", flush=True)
    done.append(run(parts_units))
    report(parts_units)
    if not args.no_build:
        for step in (Step("spec build", [py, "src/main.py", "--pdf", "--file", "dict_check.docx"],
                          last_line(r"Saved parsed data|Error|error")),
                     Step("spec", [py, "qa/check_spec.py"], last_line(r"spec paragraphs")),
                     Step("spec text", [py, "qa/text_oracle.py", "--docx", "dict_check.docx"],
                          last_line(r"differences between"))):
            print(f"  ....  {step.name}", flush=True)
            done.append(run(step))
            report(step)
            if not step.ok:
                break
        book = Step("book build", [py, "src/main.py", "--pdf", "--percent", pct],
                    last_line(r"Saved parsed data|Error|error"))
        print(f"  ....  {book.name} ({'the whole book' if args.percent == 100 else pct + '%'})", flush=True)
        done.append(run(book))
        report(book)
        if not book.ok or not os.path.exists(os.path.join("tex", "milon.pdf")):
            return finish(done, t0)

    checks = [  # the longest first
        Step("line breaks", [py, "qa/structure_oracle.py", "--percent", pct], last_line(r"findings")),
        Step("word look", [py, "qa/word_oracle.py", "--percent", pct], last_line(r"^\d+ deviations")),
        Step("text", [py, "qa/text_oracle.py", "--percent", pct], last_line(r"differences between")),
        Step("footnote bold", [py, "qa/word_oracle.py", "--footnotes"], last_line(r"footnote phrases")),
        Step("lost text", [py, "qa/check_content.py", DOCX, "debug.json", pct], last_line(r"DOCX paragraphs")),
        Step("note refs", [py, "qa/footnote_refs.py", "--percent", pct], last_line(r"footnote cross references")),
        Step("page cutting", [py, "qa/pagetest/check.py", "tex"], page_cutting),
        Step("layout rules", [py, "qa/rules.py", "tex"], layout_rules),
        Step("page numbers", [py, "qa/header_sides.py"], last_line(r"numbered pages")),
        Step("thumbs", [py, "qa/thumbs.py"], last_line(r"distinct thumbs")),
        Step("volumes", [py, "qa/volumes.py"], last_line(r"\d+ findings$|nothing to check")),
        Step("front", [py, "qa/front_print.py"], last_line(r"\d+ findings$|nothing to check")),
        Step("index", [py, "qa/index_check.py"], last_line(r"not printed whole$|nothing to check$")),
        Step("sanity", [py, "qa/sanity.py", "--percent", pct], sanity),
    ]
    if pct == "100":   # Word's pages: the whole book only (a slice ends mid-way)
        checks += [
            Step("Word's new pages", [py, "qa/page_breaks.py"], last_line(r"Word breaks before a word")),
            Step("title pages", [py, "qa/title_pages.py"], last_line(r"Word title pages")),
            Step("7th edition", [py, "qa/edition_check.py"], last_line(r"\d+ findings$")),
            Step("sources index", [py, "qa/sources_check.py"], last_line(r"\d+ findings$|nothing to check$")),
        ]
    print(f"  ....  {len(checks)} checks, {args.jobs} at a time", flush=True)
    with ThreadPoolExecutor(args.jobs) as ex:
        for step in ex.map(run, checks):
            done.append(step)
            report(step)
    if args.pagetest:
        suite = Step("pagetest suite", [py, "qa/pagetest/run.py", "--keep-going", "--jobs", "10"], pagetest_suite)
        print(f"  ....  {suite.name}", flush=True)
        done.append(run(suite))
        report(suite)
    if args.web:
        web = Step("web book", [py, "qa/check_web.py"], last_line(r"ALL PASS|FAILED"))
        print(f"  ....  {web.name} (qa/check_web.py; its steps in output/check_web.log)", flush=True)
        done.append(run(web))
        report(web)
    return finish(done, t0)


def finish(done: List[Step], t0: float) -> int:
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as f:
        for s in done:
            f.write(f"===== {s.name}: {'PASS' if s.ok else 'FAIL'} (exit {s.code}, {s.secs:.0f}s)\n"
                    f"$ {' '.join(s.cmd)}\n{s.out}\n")
    bad = [s.name for s in done if not s.ok]
    print(f"{'ALL PASS' if not bad else 'FAILED: ' + ', '.join(bad)}  ({(time.time() - t0) / 60:.1f} min; "
          f"full output in {LOG})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
