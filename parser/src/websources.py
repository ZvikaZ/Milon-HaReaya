"""The book's abbreviation lists, for the site's source cards (S1, docs/plan-source-abbreviations.md).

The front matter (front.py) holds two lists, each line its own entry: "ABBR [(volumes)] - TEXT". webber passes their
lines here and writes the result as index/sources.json:
    {"rows": [[abbr, volumes, text, group, entry id], ...], "aliases": {name: abbr}, "star": footnote}
- volumes: "(א־ה)" after the abbreviation, or a list of single letters joined by commas ("מה"ה א, ב, ג, ד"); a single
  letter without a comma is part of the abbreviation ("מא"ה ב", "א"ת ב": books of their own);
- a line without " - " continues the line before it (a volume's details on the next line), unless it is a heading
  (its whole text bold) or the list's footnote ("* ללא ציון שנת הוצאה.");
- group: "כתבי הראי"ה" for the first list; in the second, its bold sub-headings ("כתבי הרצי"ה:", "כתבי הרד"ך:").
"""
import re

# the lists, by their front section's short name (front_sections.csv), and the group a list starts in
LISTS = (("קיצורי הראי״ה", 'כתבי הראי"ה'), ("קיצורי הרצי״ה והרד״ך", None))

# the names the text cites books by besides the lists' abbreviations (sources.csv's own rows say the same). Other
# book names in the text (משפט כהן, דעת כהן, מציאות קטן, ...) are in neither list: they stay plain, never aliased.
ALIASES = {"קובץ": 'ש"ק', "קבצים": "קבצ'", "פנק": "פנק'", 'אוה"ק': 'א"ק', "מאמרי הראיה": 'מ"ר', "עין איה": 'ע"א'}

LINE = re.compile(r"^(?P<a>\S.*?)\s+-\s+(?P<t>.*)$", re.S)
PAREN_VOLS = re.compile(r"^(?P<a>.*?\S)\s*\((?P<v>[^()]+)\)$")
LIST_VOLS = re.compile(r"^(?P<a>.*?\S)\s+(?P<v>[א-ת](?:\s*,\s*[א-ת])+)$")


def ws(text):
    return re.sub(r"\s+", " ", text).strip()


def norm_quotes(text):
    return text.replace("״", '"').replace("׳", "'")


def split_abbr(head):
    """'אג' (א־ה)' -> ("אג'", "א־ה"); 'מה"ה א, ב, ג, ד' -> ('מה"ה', "א, ב, ג, ד"); 'מא"ה ב' -> ('מא"ה ב', "")"""
    head = ws(norm_quotes(head))
    for rx in (PAREN_VOLS, LIST_VOLS):
        m = rx.match(head)
        if m:
            return m.group("a"), ws(m.group("v"))
    return head, ""


def parse_lists(lists):
    """lists: [(group the list starts in or None, [(entry id, text, whole text bold)])] -> sources.json's dict"""
    rows, star = [], None
    for group, lines in lists:
        cur = None
        for id_, text, bold in lines:
            t = ws(norm_quotes(text))
            if not t:
                continue
            if bold:
                if t.startswith("כתבי"):
                    group = t.rstrip(": ")
                cur = None
                continue
            if t.startswith("*"):
                star = t
                cur = None
                continue
            m = LINE.match(t)
            if m:
                abbr, vols = split_abbr(m.group("a"))
                cur = [abbr, vols, ws(m.group("t")), group, id_]
                rows.append(cur)
            elif cur is not None:
                cur[2] = ws(cur[2] + " " + t)
    return {"rows": rows, "aliases": dict(ALIASES), "star": star}
