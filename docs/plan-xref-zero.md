# Plan: unlinked circle references to zero (#25)

The user (17/11): every unlinked circle (°) is a defect: either our rule is missing (fix `webber.resolve`) or the
Rav's slip (a list for him). An old TODO of 2016 asked for the same (OLD-main.py: "smarter links on circles ('Oneg'
with and w/o Vav, 'zohama' with Alef or He)").

**Scope:** 17,931 circles of the 27/11 DOCX, in entries and in footnotes (`note_html` calls `linkify` too); the
front matter has one ° (the signs' legend, not a reference). **1,355 link nowhere** (`webdata/report.txt`). The
ceiling exists: `qa/xref_unlinked.txt`, read by `web_check --xref-ceiling`; each step **lowers** it.

## Measured (27/11, lab: `xref_unlinked.py`, `xref_proto.py` → `lab/xref_proto.tsv`)

A prototype links 412; a review of every row (reviewer, round 1) found wrong ones beyond those first named. Right:
the abbreviations, the article (רז → הרז), the plain edge+prefix rows, and derivations like חמריות, נשמתית,
שכינתא, פלפולא, ימינא, ברכתא. Wrong, and what causes each:

| wrong link | cause | fixed by |
|---|---|---|
| לנהורא → נהר, עלמא → עלומה, כולא' → כלה, גליא → גילה | Aramaic א dropped, then the ו/י skeleton | rule 5: no skeleton after a derivation; ≥3 letters left |
| אליו" → אל, כגיגית" → גג, הבונים" → בנים, דעהו" → דעה | a quotation's word through the loose rules | rule 1: no skeleton, an inflection only to 4+ letters |
| ליה" → יה | a prefix leaving 2 letters (`variants()` allows it) | rule 1: a prefix other than ה leaves 3+ letters |
| ושד' → שד | a final ׳ is an abbreviation's, not a quotation's | rule 1: only ״/" is a quotation mark |
| לה"ר → הר, (ה"כל" passed by chance) | "an abbreviation headword" matched "הר" in quotation marks | rule 2b: a quote between two letters, the word not wrapped in quotes |
| מוסריות → מסורת, טיול → טל, צור → יוצר, הישע → יהושע, גן → גוון, ספינות → סופנת, פיך → פך | the skeleton (all ו/י dropped) on the word as written | rule 3's narrow definition |
| עשר → עושר, יצר → יוצר, ברא → בורא, טהר → טהור | ו/י inside a 3-letter word | 3-letter words left out of rule 3 (the Rav's list) |
| נצחיות → קבלה/נצח (the sefira) | the same-section preference after a loose rule | see "Preference" below |

## The rules (in `webber.resolve`, after today's: they act only where today's find nothing)

1. **Edges.** Quotation marks (״ or ") at the start or end of a word, or right after its prefix letters when it
   also ends in one (ה"כל", כ"טביעת־עין"), are a quotation's; dropped. A geresh (׳ or ') is never dropped: it marks
   an abbreviation (ד', ושד'). Round/square brackets inside a word are dropped, their letters kept ((כ)חטיבה →
   כחטיבה). The result gets exact, prefix and article; a prefix other than the article ה must leave 3 letters or
   more (האם" → אם, but not ליה" → יה); an inflection only when its result keeps 4 letters or more (אבותם" →
   אבות, הלכות" → הלכה; not אליו" → אל, דעהו" → דעה); **never the skeleton**.
2. **Abbreviations** (a ״/"/׳/' between two letters, the word not wrapped in quotation marks):
   a. `parser/abbreviations.csv` (abbreviation, phrase): the book's general abbreviations, **not sources'**
      (book titles are `sources.csv`'s). Written by hand, holding only abbreviations some circle of the book uses;
      the phrases checked against the abbreviations lists of `input_dict/פתיחה.docx` where they appear there. The
      phrase is resolved by today's rules, with or without a prefix letter off the abbreviation. Guards in
      `web_check`: a row whose phrase links to no entry fails (dead); a row that no circle uses fails (unused); a
      row whose abbreviation is itself a headword fails (exact wins); one pinned case per row in `xref_cases.csv`.
   b. a prefix letter off the abbreviation, to a headword that is the same abbreviation (its text has a quote
      between two letters): הקב"ה → קב"ה, היו"ד → יו"ד, האר"י → אר"י.
3. **Spelling of the word as written:** the circle word and a headword word differ only by ו/י **inserted inside**
   the shorter (not as its first or last letter), at most 2 inserted, the shorter **4 letters or more** (עבירה →
   עברה, גזרה → גזירה, מירוק → מרוק, אלילות → אליליות). 3-letter words (נעם, עון, ענג, זהר, עשר, יצר, ברא, טהר)
   are left out: they go to the Rav's list by word; what he confirms becomes rows of a word table like
   abbreviations.csv (a table of the language, by word, not by place).
   **Today's "+spelling" step** (the full skeleton, in `resolve`, on loose forms) stays for today's links (no link
   that works changes), but the new rules don't feed it; and `report.txt` lists today's "+spelling" links that
   rule 3's definition would reject, for an eye check (a wrong link today is a bug too; any found go to the
   fixes, with their own measurement).
4. **The article:** a one-word circle reaches a headword that is the same word with ה (רז → הרז).
5. **Derivation endings**, each a named sub-rule in the report (`derivation:yut`, `derivation:tit`,
   `derivation:it`, `derivation:aramaic-a`, `derivation:he-alef`, `derivation:elk`): -יות → -י/stem (חומריות),
   -תית/-תי → -ה (נשמתית), -ית → stem (גשמית); Aramaic final א → ה or dropped (שכינתא, פלפולא); final ה ↔ א
   (הרמוניה ↔ הרמוניא); אלק → אלה. The result must keep 3 letters or more; then exact, prefix, article and one
   inflection; **never the skeleton**. Doubtful (הדבריות → דבור): listed in the eye check, decided there.

Order 1-5; each link reported under its rule and sub-rule.

**Preference.** `lookup` prefers the circle's own section, then the general entries, then the first. For a link
found by rule 5 the order is: **the general entries, then the circle's own section, then the first** (נצחיות in
קבלה → נצח the general term, not the sefira; הבינתית in קבלה still → קבלה/בינה, which the general section lacks).
The other rules keep today's order. The eye check lists every rule-5 link whose target differs from what today's
order would pick.

## The proof that nothing else changes

In the lab (not committed): all 17,931 (entry, word, target) triples of the build before and after; every
difference must be a circle unlinked before. A wrong link lowers the unlinked count, so the ceiling can't catch
it: hence the full eye check of every new link (`report.txt` lists them by rule), before the commit.

## Pinned cases

`qa/xref_cases.csv` gets a "not this entry" form: target `!X` (the circle must not link to X); `check_xref_cases`
reads it. Pinned: one case per rule and per abbreviation row; the wrong links of the table above as `!X`
(לנהורא ↛ נהר, אליו ↛ אל, ליה ↛ יה, ושד' ↛ שד, לה"ר ↛ הר, מוסריות ↛ מסורת, טיול ↛ טל...). The eye check also
flags rule 3's verb-to-noun links (זרחה → זריחה, האצילה → האצלה). These pin the rules' behaviour;
they are tests, not a list that changes links.

## The rest: the Rav's list

What no rule links goes to the Rav as a questions PDF (like the other rounds), grouped by word with its count and
places (section, headword), the headwords that share a word with it, and the question: which entry, or should the
circle go. First page: השי"ת (66: no entry "השי"ת" or "השם יתברך"), then the 3-letter spelling words (8), the
rejected derivations (נהורא, עלמא: "which entry?"), then by count. The user sees it before it is sent.

## Part 2 (after): one circle, several entries

A circle that can reach several entries shows them all in the preview card (the user's second point). Its own plan
(webber's `data-to` holds a list; the site's card).

## Relation to the language-model work (docs/plan-xref-nlp.md, waiting for the user)

The model reorders candidates of today's rules; these rules add candidates where none were. If the model is
accepted, its run covers the new ones too.

## Steps

1. The rules in webber, with tests (pinned cases first, failing; then the rules).
2. The before/after triples in the lab; the eye check of every new link; fixes.
3. Lower `qa/xref_unlinked.txt`; `qa/check_web.py` all green; commit.
4. The Rav's list (a questions PDF), for the user.
5. Part 2's plan.
