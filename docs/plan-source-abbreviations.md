# Plan: a source's abbreviations, opened (S1, 20/11/2026)

## 1. Goal

A reader's suggestion (status.md S1, forwarded by the user 19/11; "do the easy one", then "start s1", 20/11):
"an option to expand the source's abbreviations, or a floating help panel, e.g. 'א"ל'". Today a source
(`<span class="src">[א"ק א עט]</span>`) does nothing when tapped, and the abbreviations are explained only in the
book's opening, in two lists few readers find.

A tap (a click on a computer) on a source opens a small card naming each book it cites:

```
[עפ"י א"ק ג רמה, ע"ר א יח]
א"ק   (א־ד) אורות הקודש, כרך א … (its line in the list)
      כתבי הראי"ה
ע"ר   עולת ראיה … (its line)
      כתבי הראי"ה
                                                    כל הקיצורים ›
```

## 2. The data: from the book's own lists (webber)

The lists are the front matter's sections "קיצורי הראי״ה" and "קיצורי הרצי״ה והרד״ך" (`front_sections.csv`,
`lines yes`: each line is an entry already, `פתיחה/<short>/#n`). Taken from there, never kept by hand: a new
`פתיחה.doc` updates the cards.

webber writes `index/sources.json`: `[[abbr, text, group, id], ...]`
- A line `ABBR [(volumes)] - TEXT` (the dash between tabs or spaces) gives `abbr` (the abbreviation as printed, its
  volume letters included where the list writes them as part of it: "מא"ה ב", "א"ת ב", "שי' ת"ת"), `text` (the
  volumes in parentheses, if any, then TEXT), and `id` (the line's entry: "כל הקיצורים" opens the list there).
- A line without " - " that is not a heading (bold) nor the list's footnote ("* ללא ציון שנת הוצאה.") continues the
  line before it: its text is appended (אג', ג"ר, ע"א, פנק', ל"י, שי' continue so).
- `group`: the list's heading in force: "כתבי הראי"ה" for the first list, "כתבי הרצי"ה" / "כתבי הרד"ך" by the bold
  sub-headings of the second.
- The "*" of a line (no year) stays in its text; the card adds the list's footnote under a line that has one.

web_check: every abbreviation of `parser/sources.csv` that names a book of these lists (its first 40 rows, the
list's own) is found in `sources.json`; no abbreviation twice; every `id` is a front entry.

## 3. Finding the books in a source (site, `src/sources.ts`)

`booksIn(text, list)`: the source's text is split into words (spaces, commas, parentheses, brackets); at each word,
the longest abbreviation that matches the words there (one or two words: "שי' ת"ת", "מא"ה ב") is taken, and its
words skipped. Quote marks compare as one (״ = ", ׳ = '). Each book once per card, in the order cited. Words that
are no abbreviation ("עפ"י", page numbers, "שם", a Bible book) are skipped. A source naming none opens nothing:
the tap goes on as a tap on the text (the bars).

`sources.json` (about 6 KB) is fetched at the first tap on a source, not before.

## 4. The card

A new sheet kind `{ kind: 'src', text, anchor }`, drawn like a reference's card (the same sheet: a bottom sheet on a
phone, a card by the source on a wide screen): the source as printed as its title; per book the abbreviation (bold),
its text, the group (muted); the footnote "* ללא ציון שנת הוצאה." under a line with "*"; at the end "כל הקיצורים",
opening the first book's line in its list (`#/e/<id>`: the list, at that line).

No hover card: sources are on nearly every line, and a card at every pass of the mouse would be noise. The source
gets a pointer cursor and a dotted underline on hover (wide screens), so it reads as something to click.

The settings' "sources off" hides sources, and so their cards.

## 5. Tests

- webber/web_check: as in 2, on the full book; the spec book has no front matter (nothing to write, the site works
  without `sources.json`: a tap opens nothing).
- `site/test/sources.test.ts`: `booksIn` on cases from the book: one book; "עפ"י" before; two books; a two-word
  abbreviation beats its first word ("שי' ת"ת" over "שי'"); "מא"ה א" (volume after) vs "מא"ה ב" (an abbreviation
  of its own); ״/" alike; "שם קעב" nothing; a Bible book nothing.
- screens: a tap on a source opens the card with the books' texts; "כל הקיצורים" goes to the line's entry; a source
  with no abbreviation opens nothing; the file is fetched once.
- browser (full book): a tap on a source in the reader shows its book's full name; phone and wide.

## 6. Review round 1 (rejected; all eleven taken)

1. **Volumes without parentheses**: a trailing list of single letters joined by commas is the volumes ("מה"ה א, ב,
   ג, ד" → abbr "מה"ה", volumes "א, ב, ג, ד"). A single trailing letter without a comma stays in the abbreviation
   ("מא"ה א" … "מא"ה ד", "א"ת ב": books of their own).
2. **web_check, exactly**: every abbreviation of `sources.csv`'s rows 2-59 (the two lists' own) equals an abbreviation
   of `sources.json` or is the start of one followed by a space ("מא"ה" → "מא"ה א"…); every alias (4) leads to an
   abbreviation of the lists; no abbreviation twice; every `id` is a front entry; every list line with " - " is in.
3. **Tests**: "מא"ה א/ב/ג/ד" are four books; the volume-or-book case is "א"ק ב" (א"ק, volume ב) vs "א"ת ב" (a book).
4. **Aliases**: the names the text uses besides the lists' abbreviations, `SOURCE_ALIASES` in webber, each leading
   to a list abbreviation: קובץ → ש"ק, קבצים → קבצ', פנק → פנק', אוה"ק → א"ק, מאמרי הראיה → מ"ר, עין איה → ע"א.
   Written into `sources.json` as `aliases: {alias: abbr}`. Tested with "[קובץ ח עח]".
5. **A ו before an abbreviation** ("וא"ק", "ומ"ר", "ופנק'"): a word that matches nothing is tried again without a
   leading ו. Tested.
6. **"רצי"ה" / "הרצי"ה" before a book** cites the רצי"ה's words on that book: the card's line for that book opens
   with "הרצי"ה על" (muted) before the book's text. Tested.
7. **Only sources that name a book look clickable**: when a chunk (or a card's text) is shown, each `span.src` whose
   text names a book gets the class `bk`; only `.bk` gets the pointer and the dotted underline on hover, and only
   `.bk` opens a card. "[שם …]", "<…>" quotations and "(כלומר,)" are untouched and stay plain text.
8. **Synchronous taps**: `sources.json` (6 KB) is fetched when the reader first opens, so the marking (7) and the
   tap need no wait. Until it arrives (or offline before the book is saved, when it fails), no source is marked, so
   a tap is a tap on the text, as today. The saved book includes it (offline-list walks all of webdata).
9. **Sources inside cards** (a reference's or a note's card, `.sh-text`): marked the same way; a tap opens the
   source's card in place of the card, as a ° there opens its entry. Tested in screens.
10. **Groups, named**: webber names each list's group: the section "קיצורי הראי״ה" → "כתבי הראי"ה"; in "קיצורי
    הרצי״ה והרד״ך" the bold sub-headings set it ("כתבי הרצי"ה", "כתבי הרד"ך", their ":" and spaces stripped). A
    heading is a line whose whole text is bold (the stray `<b> </b>` of a line doesn't make it one); the lists' title
    lines are headings too, skipped.
11. "כל הקיצורים ‹" (the chevron pointing on in RTL). The footnote line is matched trimmed. A line with "*" anywhere
    in its text gets the footnote under it.

Approved in round 2 (20/11), with these amendments:
- 4: other book names in the text (משפט כהן, דעת כהן, מציאות קטן, …) are in neither list: they stay plain, never
  aliased to a wrong book.
- 7+8: when `sources.json` arrives, every chunk and card already shown is marked, then each new one as shown
  (screens test: the file arrives after the chunk).
- 6: "רצי"ה"/"הרצי"ה" labels only the next book; "רצי"ה שם …" names none; "מבוא הרד"ך" triggers nothing (a test:
  "א"ק א … מבוא הרד"ך" shows א"ק only); a book cited plainly and after "רצי"ה" shows twice, labelled.
- 5: the prefixes stripped, when the whole word matches nothing: ו, ב, וב ("ובע"ר", "בשי'"; "ב"ר" stays itself).
- A list abbreviation right after פנקס, סימן, הערה, פרק, אות or עמ' is a number, not a book ("השמטות מפנקס מ"א").

## 7. After the user's look at the preview (21/11)

- **Hover too** ("show it also on hover"): on a wide screen with a mouse, resting on a marked source opens its card
  as a reference's does (peek.ts); this replaces "no hover card" of section 4.
- **"שם"** ("שם XX means the same book referenced in previous citation, but page XX. or maybe שם שם X might mean
  same book, same chapter, Pasuk X"): "שם" / "ושם" (not "בשם", "in the name of") is the last book of the source
  before it in the same chunk (or card); the card shows "שם", then "המקור הקודם, <abbr>:" and that book's line.
  A source before that names no listed book (a Bible verse, "שם" a chunk's first source) leaves "שם" plain:
  "שם שם X" after a verse is that verse, not one of the lists' books. Replaces "[שם …] stays plain" of 6.7.
