"""Unit checks of src/parts.py, the appendices' part titles (the Rav's answer 26):

    uv run python qa/parts_test.py

- a paragraph starting with a title the contents list names is that part's heading;
- a title split over two paragraphs (the Rav's DOCX of 23/12/2026, ledger 12: "פרושי מילים והגדרות בכתבי הרב" then
  "מהרב צבי ישראל טאו", where the contents list has "..., מהרב צבי ישראל טאו") is one heading: the first paragraph
  opens it, the second continues it;
- a paragraph that only starts like a title's first word is no heading.
Synthetic titles (the repo holds no book text). Exit 1 on any failure.
"""
import sys

sys.path.insert(0, "src")
import parts  # noqa: E402

bad = []
p = parts.Parts()
p.learn("התוכן:\n-  אבג דהו\n-  זחט יכל מנס, עפצ קרש\n-  תשר")
if p.heading("אבג דהו:", []) != (parts.NEWPAGE, "אבג דהו"):
    bad.append("a whole title is not a heading")
if p.heading("זחט יכל מנס ", []) != (parts.NEWPAGE, "זחט יכל מנס"):
    bad.append(f"a title's first paragraph: {p.heading('זחט יכל מנס ', [])}")
q = parts.Parts()
q.learn("התוכן:\n-  אבג דהו\n-  זחט יכל מנס, עפצ קרש\n-  תשר")
q.heading("זחט יכל מנס ", [])
if not q.continues("עפצ קרש"):
    bad.append("the title's second paragraph does not continue it")
if q.continues("עפצ קרש"):
    bad.append("a continuation taken twice")
if any(t.startswith("זחט") for t in q.missing()):
    bad.append(f"a split title counted missing: {q.missing()}")
r = parts.Parts()
r.learn("התוכן:\n-  זחט יכל מנס, עפצ קרש")
if r.heading("זחט", []) is not None:
    bad.append("one word like a title's start is a heading")
if r.heading("זחט יכל מנס ", []) and r.continues("ואו בגד"):
    bad.append("an unrelated paragraph continues a title")
for b in bad:
    print("  " + b)
print(f"parts: {len(bad)} failures")
sys.exit(1 if bad else 0)
