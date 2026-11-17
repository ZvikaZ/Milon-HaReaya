# hopefully, I will get a new delivery of python-docx supporting szCs
# (see https://github.com/python-openxml/python-docx/issues/248 )
# in the meanwhile, I've hacked it locally
import sys

import footer
from styles_table import StylesTable

sys.path.insert(0, r"C:\Zvika\PycharmProjects\python-docx")
sys.path.insert(0, r"C:\Users\sdaudi\Github\python-docx")
import docx  # from aforementioned path
from format_classifier import FormatClassifier  # noqa: E402  (after the patched docx is on the path)
from brackets import Brackets  # noqa: E402
from noterefs import NoteRefs  # noqa: E402
import hyperlinks  # noqa: E402
import bidi  # noqa: E402

import docx_fork_ludoo
import logging
import re
import os

logger = logging.getLogger(__name__)

from fixers import (
    fix_sz_cs,
    fix_b_cs,
    fix_misc_attrib,
    fix_unknown,
    fix_DefaultParagraphFont,
    fix_section_name,
    fix_newlines_with_spaces_between,
    get_fonts,
)
from styles import styles, sizes, bold_type, run_style_id
from helpers import (
    is_subject,
    is_prev_subject,
    is_prev_newline,
    is_prev_meuyan,
    is_subject_small_or_sub_subject,
    is_paren_or_space,
)


def is_footnote_recurrence(run, type):
    # a number in superscript, that's not defined as a footnote
    try:
        return (
            run.element.rPr.vertAlign is not None
            and type != "footnote"
            and run.text.strip().isdigit()
            and list(run.element.rPr.vertAlign.values())[0] == "superscript"
        )
    except AttributeError:
        return False


def make_sub_subject(subj):
    if subj == "subject_small":
        return "sub-subject_normal"
    elif subj == "subject_light":
        return "sub-subject_light"  # a תלמידים headword right after another one ("חילוני - נשמה חילונית")
    else:
        return subj


LETTERED = re.compile(r"[א-תA-Za-z0-9]")


def small_subheading(para):
    """A 10pt bold phrase between a headword and 9pt text, with a 9pt dash on either side of it (in Word the dashes
    belong to the entry's 9pt text: "אורות" - "(עניינו של ספר אורות)" - שלמות...; "יעקב - מדתו של יעקב - מזג..."),
    prints 9pt bold, the text's size: the Rav's answer to question 14 (17/11/2026, option C, "תת־כותרת שאחרי
    כותרת הערך"). A 10pt bold phrase followed by a 10pt dash is a sub-headword, defined like the ones later in
    the entry ("אור וכלים - אור - משמעות... כלים - הגילויים"; his answer to the same question: 10pt bold, as in
    Word), and so is one after a 10pt dash. Until Nov 2026 every 10pt bold printed 10pt bold (his answer 6 of
    16/11/2026). Its own type, lead_sub-subject_small, or fake_lead_sub-subject_small for a fake one (\\צמשנה;
    the website shows them as in Word, sub-subject_normal and fake_sub-subject_normal). In place."""
    def dash9(item):
        return item[0] == "definition_small" and item[1].strip().startswith("-")

    def aside(item):  # footnotes and spaces, on the same line
        return item[0] != "new_line" and (item[0] in ("footnote", "footnote_recurrence") or not item[1].strip())

    for i, (type, text) in enumerate(para):
        # (a footnote mark on the headword makes the phrase a fake sub-headword, step 3: "ירושלים מקודשת מכל
        # ארץ־ישראל°¹ - ירושלים מקודשת מכל ומתוך כל ארץ־ישראל - ..."; it stays fake, for the website)
        if type not in ("sub-subject_normal", "fake_sub-subject_normal"):
            continue
        # before it: a 9pt dash, then the line's headword
        j = i - 1
        while j >= 0 and aside(para[j]):
            j -= 1
        if not (j >= 1 and dash9(para[j]) and not LETTERED.search(para[j][1])):
            continue
        j -= 1
        while j >= 0 and aside(para[j]):
            j -= 1
        if not (j >= 0 and para[j][0] in ("subject_normal", "subject_small")):
            continue
        # after it: a 9pt dash
        k = i + 1
        while k < len(para) and aside(para[k]):
            k += 1
        if k < len(para) and dash9(para[k]):
            para[i] = ("fake_lead_sub-subject_small" if type.startswith("fake") else "lead_sub-subject_small", text)


def glue_open_bracket(para):
    """A source's "[" that Word left at the end of the text before it moves to the item it opens: "...ומלבב [" at
    10pt, then "קבצ' ב קלג (פנק' ד שסב)]." at 9pt. Step 4 below sees a source only in a whole bracket, so until Nov
    2026 the source was typed as text and its "[" printed at the text's size (about 25 places in the book). Only
    when the next item is text or a source and closes the bracket: "(ומתארגן) [" before a bold "ומתארגנים" and an
    editor's "[אצ"ל: ...]" whose "]" comes later stay as in Word. In place."""
    for i in range(len(para) - 1):
        type, text = para[i]
        ntype, ntext = para[i + 1]
        stripped = text.rstrip()
        if (stripped.endswith("[") and ("definition" in ntype or "source" in ntype)
                and "]" in ntext and "[" not in ntext.split("]", 1)[0]):
            para[i] = (type, stripped[:-1] + text[len(stripped):])
            para[i + 1] = (ntype, "[" + ntext)


def analyze_and_fix(para, brackets=None, where=""):
    # unite splitted adjacent similar types
    prev_type, prev_text = None, ""
    new_para = []
    blank_so_far = True  # nothing but whitespace in the paragraph so far
    for raw_type, text_raw in para:
        text = text_raw.replace("@", "")
        if re.fullmatch(r"◊+", text):
            # (a line break or a space before it is still a new paragraph: "\n◊◊◊\n" printed the ◊ at the
            # column edge until Nov 2026 - 7 places, the Rav's rejects2 p16)
            if blank_so_far:
                # new paragraph with meuayn
                type = "centered_meuyan"
                # see below, end of function, we're going to fix it...
            else:
                # regular meuyan, doesn't need to be centerized
                type = "s02Symbol"
        else:
            type = raw_type
        blank_so_far = blank_so_far and text.strip() == ""
        if prev_type:
            if (
                (type == prev_type)
                or (
                    is_subject_small_or_sub_subject(type)
                    and is_subject_small_or_sub_subject(prev_type)
                )
                or (
                    prev_type != "footnote"
                    and prev_type != "footnote_recurrence"
                    and text.strip() in ("", "°", "־", ",")
                )
            ):
                prev_text += text
            elif prev_type == "centered_meuyan" and type == "s02Symbol":
                prev_text += text
            else:
                new_para.append((prev_type, prev_text))
                prev_type, prev_text = type, text
        else:
            prev_type, prev_text = type, text
    new_para.append((prev_type, prev_text))

    # make new_lines stand on their own
    para = new_para
    new_para = []
    for type, text in para:
        lines = text.split("\n")
        if len(lines) > 1:
            for i, line in enumerate(lines):
                if line:
                    new_para.append((type, line))
                if i + 1 < len(lines):
                    new_para.append(("new_line", "\n"))
        else:
            new_para.append((type, text))

    # fix wrong subjects
    para = new_para
    new_para = []
    for index, (type, text) in enumerate(para):
        # if 'subject' in type:
        if is_subject(para, index):
            # real subject is either:
            # first
            # after new_line and empty
            # after subject,"-"
            # after Meuyan
            # second, and after '"'
            if (
                (index == 0)
                or (is_prev_newline(para, index))
                or (is_prev_meuyan(para, index))
            ):
                new_para.append((type, text))
            elif is_prev_subject(para, index):
                new_para.append((make_sub_subject(type), text))
            elif new_para[index - 1][0] in ("sub-subject_normal", "subject_small"):
                new_para.append((make_sub_subject(type), text))
            elif index == 1 and new_para[0][1] == '"':
                # get rid of the wrong '"'
                new_para[0] = ("", "")
                new_para.append((type, '"' + text))
            else:
                new_para.append(("fake_" + type, text))
        elif "subject" in type:
            # it's got a subject, but 'is_subject' failed
            # use 'fake' only if there's real text
            if not is_paren_or_space(text):
                new_para.append(("fake_" + type, text))
            else:
                # take prev type of it's nothing special, otherwise take generic type, as it doesn't really matter
                try:
                    new_type = (
                        new_para[-1][0]
                        if "definition" in new_para[-1][0] or "source" in new_para[-1][0]
                        else "definition_normal"
                    )
                except IndexError:
                    new_type = "definition_normal"
                new_para.append((new_type, text))
        else:
            new_para.append((type, text))

    small_subheading(new_para)

    # fix missing 'source's
    para = new_para
    glue_open_bracket(para)
    new_para = []
    source_pattern = re.compile(r"(.*)(\[.*\])(\..*)")
    closing = re.compile(r"(.*)(\[.*\])(\s*)")  # the bracket ends its item, the period opens the next one
    for i, (type, text) in enumerate(para):
        g = source_pattern.match(text)
        if not g and i + 1 < len(para) and para[i + 1][1].startswith("."):
            g = closing.fullmatch(text)
        if g and "source" not in type:
            before, bracket, after = g.group(1), g.group(2), g.group(3)
            depth, opened = 0, -1  # nested: [… … … … (… … … […])] - split the outer one
            for i, c in enumerate(before):
                if c == "[":
                    depth += 1
                    if depth == 1:
                        opened = i
                elif c == "]":
                    depth = max(0, depth - 1)
            if depth > 0:
                before, bracket = before[:opened], before[opened:] + bracket
        if g and "source" not in type and (brackets is None or brackets.is_source(bracket, before, where)):
            new_para.append((type, before))
            if type in [
                "definition_small",
                "fake_sub-subject_small",
                "fake_subject_normal",
            ]:
                new_para.append(("source_normal", bracket))
            elif type == "definition_normal":
                # a source the Rav left at 10pt inside a normal definition: set it like the other
                # sources of normal entries (9pt \מקור), not 8pt (it was source_small until Nov 2026)
                new_para.append(("source_normal", bracket))
            elif "light" in type:
                new_para.append(("source_light", bracket))
            else:
                print("Fix missing 'source's, unknown type: ", end="")
                print(type, bracket)
                new_para.append((type, bracket))
            new_para.append((type, after))
        else:
            new_para.append((type, text))

    # make links from circles - °
    para = new_para
    new_para = []
    pattern = re.compile("([\S־]*\S+°)", re.UNICODE)
    for type, text in para:
        # don't do this for subjects - it complicates their own link name...
        if "°" in text and "subject" not in type:
            for chunk in pattern.split(text):
                new_para.append((type, chunk))
        else:
            new_para.append((type, text))

    # fix new lines inside headings
    para = new_para
    new_para = []
    ignore_new_line = False
    for type, text in para:
        if "heading" in type:
            ignore_new_line = True
            new_para.append((type, text))
        elif type == "new_line" and ignore_new_line:
            pass
        else:
            new_para.append((type, text))

    # scan for 'empty subjects' ...
    has_subject = False
    has_definition = False
    for type, text in para:
        if "subject" in type and "fake" not in type and text.strip():
            has_subject = True
            has_definition = False
        elif "definition" in type:
            has_definition = True

    # ... and fix 'em if required
    if has_subject and not has_definition:
        # empty subject
        # TODO - might be caused by 'heading' interpreted as subject
        para = new_para
        new_para = []
        for type, text in para:
            if "subject" in type and "fake" not in type:
                new_para.append(("fake_" + type, text))
            else:
                new_para.append((type, text))

    # 'centered_meuyan' is legal only if it's the only "heavy" thing in the paragraph, otherwise, it's a regular 'meuyan"
    found_centered_meuyan = False
    should_replace_centered_meuayn = False
    for type, text in para:
        if type == "centered_meuyan":
            found_centered_meuyan = True
        elif type != "new_line" and text.strip() != "" and found_centered_meuyan:
            should_replace_centered_meuayn = True
    if found_centered_meuyan:
        para = new_para
        new_para = []
        if should_replace_centered_meuayn:
            for type, text in para:
                if type == "centered_meuyan":
                    new_para.append(("s02Symbol", text))
                else:
                    new_para.append((type, text))
        else:
            # it's a centered meuyan, and should stay such; but we don't need anything else in it
            seen_meuyan = False
            for type, text in para:
                if type == "centered_meuyan":
                    new_para.append((type, text))
                    seen_meuyan = True
                elif type == "new_line" and not seen_meuyan:
                    # a line break before the ◊ ("\n◊◊◊") is the blank line before it: kept, it merges with
                    # the previous paragraph's into the gap between entries, as an empty paragraph would
                    new_para.append((type, text))
                elif type == "new_line":
                    # redundant, and causes troubles...
                    pass
                elif text.strip() == "":
                    pass  # a space before or after the ◊ (" ◊")
                else:
                    print("Unexpected type in centered meuyan")
                    print(type, text)
                    assert False

    with open("output/debug_fix.txt", "a", encoding="utf-8") as debug_file:
        debug_file.write("---------------\n")
        for type, text in new_para:
            s = "%s:%s.\n" % (type, text)
            debug_file.write(s + " ")

    # fix
    return new_para


heading_back_to_back = False


# returns:
#  (None, None) - if no need for new section
#  ('NEW_SECTION', string) - with name of new required section
#  ('UPDATE_NAME', string) - to replace the name of newly opened section
#  ('NEW_LETTER', string) - if needs a new section, but w/o putting it in the main TOC
def is_need_new_section(para, prev_name):
    global heading_back_to_back
    for type, text in para:
        if type in ("heading_title", "heading_section"):
            if not heading_back_to_back:
                heading_back_to_back = True
                return "NEW_SECTION", text.strip()
            else:
                # the previous, and this, are headings - unite them
                if prev_name != "מדורים":
                    result = prev_name + " " + text.strip()
                else:
                    # in the special case of 'Section' heading - we don't need it
                    result = text.strip()
                return "UPDATE_NAME", result
        elif type == "heading_letter":
            try:
                section, _ = prev_name
            except ValueError:
                section = prev_name
            return "NEW_LETTER", (section, text.strip())

    # if we're here - we didn't 'return text' with a heading
    heading_back_to_back = False
    return None, None


def merge_paras(paras):
    merged_paras = [paras[0]]

    for kind, value in paras[1:]:
        prev_kind, prev_value = merged_paras[-1]

        if prev_kind == kind:
            if "heading" in kind:
                prev_value += "\n"
            merged_paras[-1] = (kind, prev_value + value)
        elif value:
            merged_paras.append((kind, value))

    return merged_paras


def lookup_run(styles_table, run, context):
    try:
        eastAsia = 'eastAsia' in list(run.element.rPr.rFonts.attrib.values())
    except AttributeError:
        eastAsia = False

    try:
        hint_cs = 'cs' in list(run.element.rPr.rFonts.attrib.values())
    except AttributeError:
        hint_cs = False

    try:
        bCs = list(run.element.rPr.bCs.attrib.values())[0]
    except (AttributeError, IndexError):
        bCs = False

    try:
        szCs = list(run.element.rPr.szCs.attrib.values())[0]
    except AttributeError:
        szCs = False

    return styles_table.lookup(
        {
            "style": run.style.style_id,
            "bold": run.bold,
            "cs_bold": run.font.cs_bold,
            "bCs": bCs,
            "font_size": run.font.size,
            "szCs": szCs,
            "font": get_fonts(run),
            "eastAsia": eastAsia,
            "hint_cs": hint_cs,
        }, run.text, context
    )


def legacy_run_type(styles_table, run, paragraph, debug_file):
    """The pre-2026 classification: styles.csv lookup on raw attributes, then the heuristic chain."""
    robust_style = lookup_run(styles_table, run, paragraph.text)
    if robust_style:
        type = robust_style
        debug_file.write(f'R:{run.text}:{type}. ')

    else:
        s = "!%s.%s:%s$" % (
            run.style.style_id,
            styles.get(run_style_id(run), run_style_id(run)),
            run.text,
        )
        # print "!%s:%s$" % (styles.get(run.style.style_id, run.style.style_id), run.text)
        debug_file.write(s + " ")
        type = styles.get(run_style_id(run), "unknown")

        if "unknown" in type and run.text.strip():
            type = fix_unknown(run)

        if type == "DefaultParagraphFont":
            type = fix_DefaultParagraphFont(run)
            # print paragraph.style.style_id, run.bold, run.font.size, s

        # elif run.bold:          #20.11.16 - Trying to fix 'fake' bold in Appendix
        if run.font.cs_bold and run.text.strip():
            type = bold_type(s, type, run)

        # centered run: map its size to a heading kind
        if (
            run.text.strip()
            and paragraph.alignment is not None
            and int(paragraph.alignment) == 1
            and "heading" not in type
        ):
            if run.font.size and run.text.strip():
                size_kind = sizes.match(run.font.size)
                if size_kind == "unknown":
                    print(
                        "!%s. Size: %d, Bool: %s, %s:%s$"
                        % (
                            size_kind,
                            run.font.size,
                            run.font.cs_bold,
                            type,
                            run.text,
                        )
                    )
                if size_kind not in ("normal", "unknown"):
                    type = size_kind

        try:
            if run.element.rPr.szCs is not None and run.text.strip():
                type = fix_sz_cs(run, type)

            if run.element.rPr.bCs is not None and run.text.strip():
                type = fix_b_cs(run, type)

        except:
            pass

        if run.text.strip():
            type = fix_misc_attrib(run, type)

    return type


def parse(doc_file_name, percent, legacy_styles=False):
    def new_page(name, appear_in_toc=True):
        return {
            "name": name,
            "items": [],
            "appear_in_toc": appear_in_toc,
            "footnotes": {},
        }

    pages = []
    cur_page = new_page(name=None)

    word_doc = docx.Document(os.path.join("input_dict", doc_file_name))
    word_doc_footnotes = docx_fork_ludoo.Document(
        os.path.join("input_dict", doc_file_name)
    )
    # a hyperlink's text is text: its runs in its place, in both readers (hyperlinks.py)
    hyperlinks.unwrap_document(word_doc)
    hyperlinks.unwrap_ludoo(word_doc_footnotes)

    unknown_list = []

    # the run classifier: effective Word formatting (formats.csv), or the legacy styles.csv + heuristics
    classifier = None if legacy_styles else FormatClassifier(word_doc)
    styles_table = StylesTable() if legacy_styles else None
    brackets = Brackets()  # is a [...] at text size a source? (sources.csv, brackets.csv)
    noterefs = NoteRefs(word_doc)  # footnote cross references: the note each one names
    directions = bidi.Directions(word_doc.styles.element)  # what Word prints left to right (bidi.py)

    # pictures in the body (w:drawing, w:pict, w:object): the book prints none of them, so say where they are (the
    # DOCX of Nov 2026 holds one, a page of "אילמה רבתי" after the entry "אתרא דיראה עילאה"; qa/sanity.py lists it)
    pictures, last_text = [], ""

    with open("output/debug.txt", "w", encoding="utf-8") as debug_file:
        limit = (len(word_doc.paragraphs) * percent) // 100 + 1

        for idx, (paragraph, footnote_paragraph) in enumerate(
            zip(word_doc.paragraphs, word_doc_footnotes.paragraphs)
        ):
            if idx > limit:
                print(
                    f"Stopping parsing after {idx} paragraphs out of {len(word_doc.paragraphs)}"
                )
                break

            if paragraph._p.xpath(".//w:drawing | .//w:pict | .//w:object"):
                pictures.append(f"paragraph {idx}, after «…{last_text[-50:]}»")
            if paragraph.text.strip():
                last_text = paragraph.text.strip()

            if paragraph.text.strip():
                # print "Paragraph:", paragraph.text, "$"
                para = []
                # A paragraph that is exactly one Hebrew letter is a letter heading (in every section of the
                # book this holds without exception). Don't rely on alignment: the Oct 2025 DOCX lost the
                # centering of 13 letters in פסוקים and 14 in מונחי קבלה ונסתר.
                is_letter_para = re.fullmatch(r"[א-ת]", paragraph.text.strip()) is not None
                debug_file.write("\n\nNEW_PARA:\n------\n")
                kinds = classifier.classify(paragraph) if classifier else None
                # the runs' texts, a stretch Word prints left to right marked (bidi.py)
                texts = bidi.isolate_paragraph(directions, paragraph, paragraph.runs)
                for k, (run, footnote_run) in enumerate(zip(paragraph.runs, footnote_paragraph.runs)):
                    if classifier:
                        type = kinds[k]
                        debug_file.write(f'F:{run.text}:{type}. ')
                    else:
                        type = legacy_run_type(styles_table, run, paragraph, debug_file)

                    if is_letter_para and run.text.strip():
                        type = "heading_letter"  # final word, overrides both classification paths

                    # NOTE: this footnote number need no fix.
                    # it is a recurrence, therefore it has no id.
                    if is_footnote_recurrence(run, type):
                        type = "footnote_recurrence"
                    # (Nov 2026: its number does need a fix: it is Word's, the book numbers the notes otherwise.
                    # The item names its note until resolve() below, noterefs.py)
                    text = texts[k]
                    if type in ("footnote_recurrence", "FootnoteReference") and run.text.strip().isdigit():
                        text = noterefs.marker(run)

                    para.append((type, text))

                    if type == "unknown" and run.text.strip():
                        if run_style_id(run) not in unknown_list:
                            unknown_list.append(run_style_id(run))
                            print(paragraph.text)
                            s = "\nMissing: !%s:%s$\n\n" % (run_style_id(run), run.text)
                            print(s)
                            debug_file.write(s + " ")

                    try:
                        # if run.footnote_references:
                        footnote_references = footnote_run.footnote_references
                        if footnote_references:
                            for note in footnote_references:
                                try:
                                    relative_note_id = (
                                        note.id
                                        - cur_page["footnotes"][1]["number_abs"]
                                        + 1
                                    )
                                except KeyError:
                                    relative_note_id = 1
                                para.append(("footnote", str(relative_note_id)))
                                cur_page["footnotes"][relative_note_id] = {
                                    "number_relative": relative_note_id,
                                    "number_abs": note.id,
                                    "content": footer.analyze_footnote(
                                        word_doc_footnotes.footnotes_part.notes[
                                            note.id + 1
                                        ],
                                        classifier.resolver if classifier is not None else None,
                                        directions,
                                    ),
                                }

                    except Exception as e:
                        print("Failed footnote_references:", e)

                para.append(("new_line", "\n"))
                para = analyze_and_fix(para, brackets, f"para {idx}: {paragraph.text.strip()[:30]}")

                op, name = is_need_new_section(para, cur_page["name"])
                if op == "UPDATE_NAME":
                    cur_page["name"] = name
                elif op == "NEW_LETTER":
                    pages.append(cur_page)
                    cur_page = new_page(name, appear_in_toc=False)
                elif op == "NEW_SECTION":
                    pages.append(cur_page)
                    cur_page = new_page(fix_section_name(name))
                else:
                    assert op is None and name is None

                cur_page["items"].extend(para)
            else:
                para = [("new_line", "\n")]
                cur_page["items"].extend(para)

    # the page being built is only appended when the next heading opens a new one -
    # without this, everything after the document's last heading is lost
    pages.append(cur_page)
    noterefs.resolve(pages)  # every page holds its notes now: the cross references get the book's numbers

    brackets.save()
    if styles_table:
        styles_table.save()
    else:
        classifier.report()

    if unknown_list:
        print("\n\nMissing:")
        print(unknown_list)
    for where in pictures:
        logger.warning(f"a picture in the DOCX that the book does not print: {where}")

    for ind, page in enumerate(pages):
        pages[ind]["items"] = merge_paras(page["items"])
        if pages[ind]["items"][0][0] == "new_line":
            pages[ind]["items"].pop(0)
        try:
            if pages[ind]["items"][-1][0] == "new_line":
                pages[ind]["items"].pop()
        except IndexError:
            pass

        pages[ind]["items"] = fix_newlines_with_spaces_between(pages[ind]["items"])

    pages = [page for page in pages if page["items"]]
    # drop all pages that have only 1 section of new_line
    pages = [
        page
        for page in pages
        if len(page["items"]) > 1 or page["items"][0][0] != "new_line"
    ]

    return pages
