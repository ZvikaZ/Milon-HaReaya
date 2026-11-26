# Plan: the print book in two volumes

Request: the Rav's answer 29 (26/11/2026, `parser/review/2026-11-26-rav-answers/answered.pdf`), and his notes:
- the book is split into two volumes; volume 2 opens with the chapter "פסוקים כמושגים ובטויי ומושגי חז"ל וקדמונים"
  (inside the part מדורים);
- volume 2's pages are numbered from א again;
- "הלשוניות גם הן ראוי שיתחילו שוב מלמעלה": volume 2's side tabs start again at the top of the page, each volume's
  tabs sharing its own page height;
- volume 2 has no abbreviations list ("מודפסת על הסימניות... אשלח לך אותם"). The PDF holds no front matter
  yet (פתיחה.doc is the website's only), so today nothing to leave out; it matters when the front matter comes to
  the PDF (a later item).

Standing constraints: never hard-wire one continuous page count; every change to milonpage.sty or the template's
spacing passes `qa/pagetest` (its P5 failure recorded in 24f74f1 was the 0-slots division, fixed in 5be82db; the
suite passed 26/11); every check of `qa/check_all.py` keeps passing.

Revised after review 1 (REJECT, 10 points; each is answered below, marked R1.n).

## Approach: one TeX document, two PDF files cut from it

One xelatex run builds the whole book, as today, with a volume break before פסוקים; after the second pass
`texer.py` cuts `tex/milon.pdf` into `tex/milon-1.pdf` and `tex/milon-2.pdf` (pymupdf, already used by the qa).

Why not two documents: the checks of `check_all` read one `tex/milon.pdf`, one `milon.lay`, one `content.tex`
against one DOCX; two documents would need every check taught to pair two of each, and two builds. Footnote
numbering and cross references are per chapter/letter anyway.

## Volume 2's first pages (R1.1, R1.9)

Volume 1 today: `\setcounter{page}{-1}` (milon.tex:45): the `\part` page "מילון הראיה" is -1, KOMA's blank back
0, the first body page 1 = א, a left-hand page (odd). Volume 2 opens with `\mymotochapter`, a `\chapter` page of
its own (`\chapterheadendvskip{\clearpage}`, page style empty), which has no blank back.

Default, mirroring volume 1: volume 2's opening page (the chapter's title page) and a blank page after it are
unnumbered (counter -1 and 0), and the body starts at א on a left-hand page. Its first sheet: front = the title,
back = blank, as volume 1's. The alternative (the title page is א, the body starts at ב on a right-hand page, no
blank) goes to the Rav in the next questions file with pictures of both, together with: a title page for volume
2 ("מילון הראיה / כרך ב") or none, and whether volume 2 repeats the part page "מדורים" (it opens inside that
part). One switch (`\milonvolblank` true/false) holds the default until he answers.

Implementation detail to settle by trying, not by reasoning: where the motto page of פסוקים falls (today the
moto's minipage follows the chapter page). The blank must come between the chapter page and the motto, or the
motto page is the blank's place; look at the pages.

## TeX (milon.tex, polythumbs.sty)

1. `\milonvolume`, written by texer right before the chapter command of the section whose short name is
   `VOLUME2_FIRST = "פסוקים"` (a texer constant, by name, not page):
   - `\end{multicols}` (kind E with Q31's right-only rule, like any chapter end; a footnote rest LaTeX ships
     after the environment stays in volume 1, R1.10), then `\cleardoublepage`, so every page of volume 1 is
     shipped before anything changes (R1.5);
   - only then: `\setcounter{page}{-1}`, `\global\setcounter{PolythumbCounter}{1}` (counters are global anyway),
     and the tab geometry switched to volume 2's slot count with **global** assignments (`\fancytabsHeight` is a
     `\setlength`, `\fancytabsCount` a `\renewcommand`: wrap them as `\global` / `\gdef` equivalents, R1.5);
   - it does **not** reopen multicols (R1.6): the chapter command that follows starts with `\end{multicols}`,
     so `\milonvolume` leaves the environment closed and the chapter command must not close it again. Either a
     flag `\ifmilon@inmulticols` that the structure commands test, or `\milonvolume` reopens nothing and texer
     emits the chapter command's body without its leading `\end{multicols}` (a variant `\mymotochapter*`). Pick
     the flag (one place); test that no empty galley goes through milonpage's balance (no extra lay row, no
     page between volume 1's last page and volume 2's first).
   - `\immediate\write\@mainaux{\string\gdef\string\milonvolumepage{\the\c@milonshipped}}`-style record of the
     PDF page index where volume 2 starts, from a shipout counter (`\AddToHook{shipout/after}` stepping a
     counter, or `\ReadonlyShipoutCounter`); `\@mainaux`, since content is `\include`d (R1.3).
2. polythumbs: the slot count per volume. Today `\AtEndDocument` writes one `\milonthumbslots`; it becomes
   `\milonthumbslotsi` (written `\immediate` to `\@mainaux` at `\milonvolume`, the counter's value then) and
   `\milonthumbslotsii` (at the end); without a break only `\milonthumbslotsi` (the whole book), so pagetest and
   slices before פסוקים keep one count; 0 slots keeps the default height. `\fancytab` reads `\tab@count`/
   `\tab@height` and `\value{PolythumbCounter}` when each page's header is built (R1.5): this is why the switch
   comes after the `\cleardoublepage`.
3. milonpage.sty: no change expected beyond what (1) shows. pagetest gets a scenario `volume` (R1.7): a real
   chapter command with `\addPolythumb` (gen.py today emits only `\mylettertitle`/`\myletterslave`, which add
   no thumbs), two chapters, `\milonvolume` between; P1-P11 pass; the P8 reference template (run.py:104,
   milonpage removed) must compile `\milonvolume` too (define it in milon.tex, not in milonpage.sty, or give
   the reference a stub). The page numbers after the break are checked on the PDF, not milon.lay.

## texer.py, widowmarks.py

4. Emit `\milonvolume` before the chapter command of `VOLUME2_FIRST`, only when that section is in the build.
   Add `\milonvolume` to `widowmarks.HEADS` (widowmarks.py:40-41), so the paragraph before it ends at it (R1.2;
   texer glues the chapter command onto the last entry's line, content.tex:23741).
5. After the second xelatex: read `\milonvolumepage` from `milon.aux`; cut `milon.pdf` into `milon-1.pdf` (PDF
   pages before it) and `milon-2.pdf` (from it). No break → no cut, no `milon-*.pdf`. `milon.pdf` stays for the
   checks.

## Checks (R1.4)

6. Page numbers: rules.py:254, structure_oracle.py:208 and pagetest/check.py:148,664,822 key by PDF page (lay
   `f[0]`) and use the book number only for parity: parity holds (both volumes' body starts odd). Changes:
   - `header_sides.py`: `book = n - off` (lines 32,39) is the PDF page less an offset: right in parity across the
     break (the blank keeps it), wrong as a number in messages for volume 2. Read the break from `milon.aux`
     and print "כרך ב עמ' N" for volume 2; on a cut file (`milon-2.pdf`) the offset is volume 2's own.
   - `text_oracle.py:311` prints `p{page - 2}`: the same treatment (a shared helper `qa/pages.py`:
     `label(pdf_index) -> "vol. 1 p. N" / "vol. 2 p. N"` from the aux; rav_notes.py and sanity.py use it where
     they name a page).
7. `thumbs.py`: per volume: the first tab of each volume near the header rule; volume 2's tabs share their page
   height; no volume 1 tab on volume 2's pages.
8. New `qa/volumes.py` (in check_all): the two cut files together are every page of milon.pdf once, in order;
   volume 2's first page is its chapter page (the text "פסוקים" at its top); its first numbered page prints א on
   the left-hand side; volume 1's last page holds the end of the section before פסוקים. Without a break, it
   says so and passes.

## Review 2 (APPROVE), folded in
- The blank page after volume 2's chapter page is `\thispagestyle{empty}` (it is shipped inside
  `\chapterheadendvskip`, before `\mychapterthumb`: with a header it would print `\alph{0}` and a stale tab).
  `qa/volumes.py` checks that volume 2's chapter page and blank page carry no number and no tab text.
- Plain `\setcounter` (already global; `\global\setcounter` is a prefix error); only the tab height/count need
  global assignments.
- The break record is `\ReadonlyShipoutCounter + 1`, written right after the `\cleardoublepage`: the first PDF
  page of volume 2. The multicols flag is honoured by every structure command that opens with `\end{multicols}`,
  through one shared macro (`\milon@endcols`), so `VOLUME2_FIRST` may name a section of any chapter kind.

## Not in this plan
- Front matter in the PDF (and leaving the abbreviations out of volume 2): a later item.
- Bookmarks: the Rav sends them.

## Order and verification
1. pagetest scenario `volume` first (fails), then TeX (1-3), then the suite passes (`--keep-going --jobs 10`).
2. texer/widowmarks (4-5) on a slice that holds פסוקים: `--percent` counts DOCX paragraphs, so find the percent
   at which פסוקים is in (R1.8; content.tex puts it at 57% of the TeX lines: try 75 and confirm the
   `\milonvolume` line is in content.tex), then the full book.
3. Checks (6-8), then `qa/check_all.py` ALL PASS on the full book, spec included.
4. Pictures of the pages around the break and volume 2's first tabs (the questions file needs them too), commit.
