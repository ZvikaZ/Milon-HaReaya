"""The bindery's sheet of thumb notches (the Rav, 28/12/2026, י״ח בטבת: "במקום הלשוניות השחורות, מגרעות", and his
sample, a bindery's sheet: review/2026-12-28-rav-thumb-notch/sample.pdf): each notch a half disc in one colour with
its name in white along its straight edge, beside the page of the book file it goes on.

Every text a tab would show is a notch: each section's name and each letter of a dictionary section ("שוות בין
בציון אות א, או בציון פסוקים, או תיאורים אלהיים"). polythumbs.sty writes, for every page whose header would carry a
tab, the tab's slot, the PDF page and its text (\\milonnotch, in milon.aux); a notch goes on the first page that
shows its text. All notches are one size, the smallest that holds the longest name ("קטנות ככל האפשר בהתאם לנצרך
להכנסת שמות המדורים בהם"), a name of two words or more on two lines, as on his sample. The page is the book file's
(texer.BOOK_PDF: milon.pdf with מפתח הערכים after the front), counted from 1, as his sample counts.
"""
import logging
import os
import re
import subprocess

logger = logging.getLogger(__name__)

NOTCH = re.compile(r"\\milonnotch\{(\d+)\}\{(\d+)\}\{([^}]*)\}")
COLOUR = "88502D"          # his sample's brown
PER_COLUMN = 13            # his sample: 13 and 12
TEX = "milon-notches.tex"


def read(aux: str) -> list:
    """[(name, PDF page of milon.pdf)] in the book's order: each tab text's first page."""
    with open(aux, encoding="utf-8", errors="replace") as f:
        first = {}
        for _slot, page, name in NOTCH.findall(f.read()):
            name = name.strip()
            if name and (name not in first or int(page) < first[name]):
                first[name] = int(page)
    return sorted(first.items(), key=lambda kv: kv[1])


def book_page(page: int, front: int, added: int) -> int:
    """milon.pdf's page in the book file: the index's pages go in after the front."""
    return page + added if page > front else page


def lines(name: str) -> str:
    """two lines for a name of two words or more, split where the lines are most even ("\\cr" between them: the
    label is an \\halign, each line centred)"""
    words = name.split()
    if len(words) < 2:
        return name
    k = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return " ".join(words[:k]) + r"\cr " + " ".join(words[k:])


def tex(notches: list) -> str:
    """the sheet: two columns (his sample's), each notch a half disc of diameter \\notchd, its name turned along the
    straight edge, and the page beside it"""
    labels = "".join(r"\notchlabel{%s}" % lines(n) for n, _ in notches)
    cols = [notches[i:i + PER_COLUMN] for i in range(0, len(notches), PER_COLUMN)]
    body = r"\hfill".join(
        r"\begin{minipage}[t]{%s}" % r"\colw" + "".join(r"\notch{%s}{%d}" % (lines(n), p) for n, p in col)
        + r"\end{minipage}" for col in cols)
    return r"""\documentclass{article}
\usepackage[a4paper,margin=12mm]{geometry}
\usepackage{fontspec}\usepackage{polyglossia}\setmainlanguage{english}\setotherlanguage{hebrew}
\setmainfont{Times New Roman}\newfontfamily\hebrewfont[Script=Hebrew]{Times New Roman}
\usepackage{tikz}\usepackage{xcolor}\definecolor{notch}{HTML}{%s}
\pagestyle{empty}\parindent0pt
\newlength\notchw \newlength\notchh \newlength\notchd \newlength\tmpw \newlength\tmph \newlength\colw
\newcommand\notchfont{\fontsize{8}{9}\selectfont\bfseries}
\newcommand\heb[1]{\texthebrew{\notchfont\vbox{\halign{\hfil##\hfil\cr #1\crcr}}}}
\newcommand\notchlabel[1]{\settowidth\tmpw{\heb{#1}}\ifdim\tmpw>\notchw\global\notchw\tmpw\fi
  \settoheight\tmph{\heb{#1}}\ifdim\tmph>\notchh\global\notchh\tmph\fi}
%% one notch: the half disc (its straight edge on the left, as the paper's edge), its name turned along that edge,
%% and its page beside it
\newcommand\notch[2]{\hbox{\tikz[baseline=(c)]{\coordinate (c) at (0,-0.5\notchd);
  \fill[notch] (0,0) -- (0,-\notchd) arc[start angle=-90,end angle=90,radius=0.5\notchd] -- cycle;
  \node[overlay,rotate=-90,text=white,inner sep=0pt,anchor=center] at (0.25\notchd,-0.5\notchd) {\heb{#1}};}%%
  \hspace{6mm}{\Large #2}}\par\vspace{3mm}}
\begin{document}
\setbox0\hbox{%s}
%% the diameter: the longest name and 1.5mm at each end, at least room for the name's lines in its depth
\setlength\notchd{\dimexpr\notchw+3mm\relax}
\ifdim\notchd<\dimexpr2\notchh+3mm\relax\setlength\notchd{\dimexpr2\notchh+3mm\relax}\fi
\setlength\colw{\dimexpr(\textwidth-1cm)/%d\relax}
%s

\vfill\begin{hebrew}\large מגרעות אצבע: לכל מגרעת חצי העיגול שלה, ולידו מספר העמוד בקובץ הספר שעליו היא יושבת
(בספירה רצה מהעמוד הראשון של הקובץ). כל המגרעות בגודל אחד: קוטר \LR{\the\numexpr(\notchd+93233)/186467\relax}
מ״מ, עומק חצי ממנו. צבע \LR{\#%s}.\end{hebrew}
\end{document}
""" % (COLOUR, labels, max(len(cols), 2), body, COLOUR)


def make(aux: str, front: int, added: int, out_dir: str) -> str | None:
    """writes milon-notches.pdf in out_dir; its path, or None without notches"""
    notches = [(n, book_page(p, front, added)) for n, p in read(aux)]
    if not notches:
        logger.info("no thumb notches in %s", aux)
        return None
    path = os.path.join(out_dir, TEX)
    with open(path, "w", encoding="utf-8") as f:
        f.write(tex(notches))
    subprocess.run(["xelatex", "-interaction=nonstopmode", TEX], cwd=out_dir, stdout=subprocess.DEVNULL, check=False)
    pdf = os.path.splitext(path)[0] + ".pdf"
    logger.info("%s: %d thumb notches (%s ... %s)", pdf, len(notches), notches[0], notches[-1])
    return pdf
