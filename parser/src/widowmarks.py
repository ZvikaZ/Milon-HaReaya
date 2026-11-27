"""Mark the body's paragraphs for milonpage.sty's widow rule (the Rav's answer to question 12, 17/11/2026: a
paragraph's last line may stand alone atop the left column, when it has four words or more, a source's words
counted).

In every body paragraph of content.tex, `\\milonw{1}` goes right before its fourth word from the end and
`\\milonw{0}` right after its last word. The package cuts a column before a paragraph's last line only when the
right column's last such mark is a 0: the 1 is then in that line, which holds the four words. A paragraph of
fewer words gets its 1 right after its first word (its last line never stands alone), as does one whose fourth
word from the end is its first (a mark before the first word would come before the paragraph starts, where
\\milonw does nothing).

A word: what TeX prints between two spaces (`\\newline` and `\\\\` part words too), where it holds a letter or
a digit (a lone dash or ◊ is not one): "תכלית הטוב [עפ"י פ"א קעז]." is five. Not counted: the footnotes'
text (`\\myfootnote{n}{...}`) and the numbers of `\\footnotemark[n]`. A mark never goes into a box (`\\mbox`): it
would not reach the column from there; it goes before or after the box.

A body paragraph: the lines (of content.tex) from one that opens with an item's command (or with text) to a
blank line, `\\newpage`, a heading's command (`\\mylettertitle{...}`, also in mid-line), or a line that opens
with another command.
"""
import re

LETTER = re.compile(r"[א-תA-Za-z0-9]")
CS_LETTERS = re.compile(r"[A-Za-z@א-ת]")
WORDS = 4  # the Rav: "ורק בשורה של ארבע מילים לפחות"

# commands that open a body paragraph (what texer writes for an item: latex_type, the Stam letters)
ENTRY = {"ערך", "צערך", "תערך", "משנה", "תמשנה", "צמשנה", "צצמשנה", "מודגשגדול", "הגדרהמודגשת",
         "צהגדרהמודגשת", "תהגדרהמודגשת", "הגדרה", "צהגדרה", "תהגדרה", "מקור", "צמקור", "צצמקור", "תמקור",
         "מעוין", "מעויןמרכזי", "מעויןמרכזיהערה", "stamletter", "stamletterinline", "footnotemark", "mycircle", "LRE", "mbox"}
SKIP = {"myfootnote": 2, "setfancyheadtitleboth": 1}  # their arguments are not the paragraph's words
# commands that print nothing in the paragraph and may stand before its first item (texer's end of an
# introduction: \newpage\setfancyheadtitleboth{...}\resetfootnotecounter)
NEUTRAL = {"setfancyheadtitleboth", "resetfootnotecounter", "noindent"}
BOXES = {"mbox", "hbox", "makebox", "fbox", "raisebox", "leftline"}
SEPARATORS = {"newline", "\\"}
VISIBLE_CS = {"hebrewmakaf": "־"}  # prints a makaf: part of a word
BREAKS = {"newpage", "par"}  # end the paragraph
# end it too, and open a line of their own (texer may write a heading right after an entry's last item)
HEADS = {"mybookname", "mytitle", "mychapter", "mymotochapter", "myintrochapter", "mysubsection",
         "mypartsubsection", "mylettertitle", "myletterweaktitle", "myletterslave", "paragraphs", "begin", "end",
         "milonvolume", "mypartchapter", "milonnewpage", "milonbackbegin", "milonbackend", "milonbackcols",
         "milonpartbacktrue"}


def _cs(tex, i):
    """The control sequence at tex[i] == "\\": (its name, the position after it and the spaces TeX skips)."""
    j, n = i + 1, len(tex)
    if j < n and CS_LETTERS.match(tex[j]):
        while j < n and CS_LETTERS.match(tex[j]):
            j += 1
        name = tex[i + 1:j]
        while j < n and tex[j] in " \t\n":  # TeX skips the spaces after a control word
            j += 1
        return name, j
    return tex[i + 1:i + 2], i + 2


def _scan(tex):
    """The paragraph's printed characters, [(its char, position before it, position after it)], and where
    its words start (indexes into that list). The positions of a character in a box are the box's."""
    chars, starts = [], []
    stack = []  # per open group: (kind, position of the command that opened a box)
    pending, pending_cs = [], None
    new_word = True
    i, n = 0, len(tex)

    def in_skip():
        return any(k == "skip" for k, _ in stack)

    def box_at():
        for k, s in stack:
            if k == "box":
                return s
        return None

    def add(ch, before, after):
        nonlocal new_word
        b = box_at()
        if new_word:
            starts.append(len(chars))
            new_word = False
        chars.append([ch, before if b is None else b, after if b is None else None])

    while i < n:
        c = tex[i]
        if c == "\\":
            name, j = _cs(tex, i)
            if name in SKIP:
                pending, pending_cs = ["skip"] * SKIP[name], None
            elif name in BOXES:
                pending, pending_cs = ["box"], i
            elif name == "footnotemark" and j < n and tex[j] == "[":
                k = tex.find("]", j)
                j = k + 1 if k > 0 else j
            elif name in SEPARATORS and not in_skip():
                new_word = True
            elif name in VISIBLE_CS and not in_skip():
                add(VISIBLE_CS[name], i, j)
            i = j
            continue
        if c == "{":
            kind = pending.pop(0) if pending else "normal"
            stack.append((kind, pending_cs if kind == "box" else None))
            i += 1
            continue
        if c == "}":
            if stack:
                kind, _ = stack.pop()
                if kind == "box" and box_at() is None:
                    for ch in chars:  # the box ends: after its characters is after its closing brace
                        if ch[2] is None:
                            ch[2] = i + 1
            i += 1
            continue
        if c in " \t\n":
            if not in_skip():
                new_word = True
            i += 1
            continue
        if not in_skip():
            add(c, i, i + 1)
        i += 1
    for ch in chars:  # (a box left open)
        if ch[2] is None:
            ch[2] = n
    return chars, starts


def mark(par):
    """One body paragraph's source with its two marks."""
    chars, starts = _scan(par)
    if not chars:
        return par
    words = [(s, starts[k + 1] if k + 1 < len(starts) else len(chars)) for k, s in enumerate(starts)]
    counted = [w for w in words if any(LETTER.match(chars[c][0]) for c in range(*w))]
    inserts = [(chars[-1][2], 0, "\\milonw{0}")]
    if len(counted) >= WORDS and counted[-WORDS] != counted[0]:
        inserts.append((chars[counted[-WORDS][0]][1], 1, "\\milonw{1}"))
    else:
        first = counted[0] if counted else words[0]
        inserts.append((chars[first[1] - 1][2], 1, "\\milonw{1}"))
    out = par
    # from the end, so that the positions stay right; where the two meet, the 1 before the 0
    for pos, _, text in sorted(inserts, key=lambda x: (-x[0], x[1])):
        out = out[:pos] + text + out[pos:]
    return out


def is_body(line):
    """A line that opens a body paragraph: with an item's command, or with text (NEUTRAL commands before
    them aside)."""
    s = line.lstrip()
    while s.startswith("\\"):
        name, j = _cs(s, 0)
        if name not in NEUTRAL:
            return name in ENTRY
        for _ in range(SKIP.get(name, 0)):  # (its argument, a group without braces inside)
            k = s.find("}", j)
            j = k + 1 if s[j:j + 1] == "{" and k > 0 else j
        s = s[j:].lstrip()
    return bool(s) and s[0] not in "{}%"


def _lines(tex):
    """content.tex in lines (a newline outside braces ends one), each with what parts it from the next: "nl"
    (one newline: the paragraph may go on), "par" (a blank line, \\newpage or \\par: it ends)."""
    out, depth, start, i, n = [], 0, 0, 0, len(tex)
    while i < n:
        c = tex[i]
        if c == "\\":
            name, j = _cs(tex, i)
            if name in BREAKS and depth == 0:
                out.append((tex[start:i], "nl"))
                out.append((tex[i:j], "par"))
                start = i = j
                continue
            if name in HEADS and depth == 0 and tex[start:i].strip():
                out.append((tex[start:i], "par"))
                start = i
            i = i + 1 + len(name) if CS_LETTERS.match(name[:1] or " ") else i + 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        elif c == "\n" and depth == 0:
            m = re.match(r"\n[ \t]*(\n[ \t]*)*", tex[i:])
            out.append((tex[start:i], "par" if "\n" in m.group()[1:] else "nl"))
            out.append((m.group(), "sep"))
            start = i = i + m.end()
            continue
        i += 1
    out.append((tex[start:], "par"))
    return out


def mark_all(tex):
    """content.tex with every body paragraph marked."""
    out, group = [], []  # group: the pieces of the paragraph being read (lines and the newlines between them)

    def flush():
        if group:
            out.append(mark("".join(group)))
            group.clear()

    for text, kind in _lines(tex):
        if kind == "sep":
            (group if group else out).append(text)
            continue
        if group and (not text.strip() or text.lstrip().startswith("\\") and not is_body(text)):
            # a line of another command ends the paragraph (a heading's)
            seps = []
            while group and not group[-1].strip():
                seps.insert(0, group.pop())
            flush()
            out.extend(seps)
        if group or is_body(text):
            group.append(text)
        else:
            out.append(text)
        if kind == "par":
            flush()
    flush()
    return "".join(out)
