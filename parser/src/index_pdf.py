"""מפתח הערכים (the entries' index) in volume 1: Word's PDF of input_dict/מפתח הערכים.docx, at the book's page size.

The Rav, 2/12/2026 (ledger 8.25): "את מפתח הערכים נעביר לpdf כמו שזה, וזה יהיה תקין להדפסה"; questions file 8,
3/12/2026: Q43 "כך לעשות." (shrink its pages, 21.4 x 27.5cm in Word, to the book's 20.7cm x 10.7in), Q44 "לא – בלי
לשונית" (no tab). So the index is not typeset: Word prints it (its own header and page numbers, from 23), and
texer.cut_volumes puts its pages into milon-1.pdf after the volume's opening page and its back, before page א, each
scaled by the smaller of the two ratios (about 0.967) and centred on a page of the book's size; an odd count gets a
blank page after it, so page א stays a left-hand page. milon.pdf (the checks' book) holds no index.

Word's PDF is input_dict/מפתח הערכים.pdf (gitignored, the book's text), made by Word through COM (pywin32) from the
DOCX when it is missing or older than the DOCX. Without the DOCX, or without Word for a PDF that is out of date: a
warning, and no index (the build goes on). qa/volumes.py checks the pages.
"""
import os
import shutil
import tempfile

from logger_config import get_logger

logger = get_logger(__name__)

# parser/input_dict, wherever the caller stands (texer.cut_volumes runs in tex/)
_INPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "input_dict")
DOCX = os.path.join(_INPUT, "מפתח הערכים.docx")
PDF = os.path.join(_INPUT, "מפתח הערכים.pdf")
OPENING_PAGES = 2       # volume 1's opening: its title page (פתיחה's; without it \mybookname's) and its blank back
# the PDF the Rav's own Word makes (3/12/2026, ledger 10.9: our Word breaks the index's pages elsewhere than his, "אני
# חושב שנשאיר את העמודים בעימוד כפי שהוא אצלי בוורד"): when present it is the index, never overwritten
RAV_PDF = os.path.join(_INPUT, "מפתח הערכים.rav.pdf")


def source(docx_path: str = DOCX, pdf_path: str = PDF, rav_pdf: str = RAV_PDF):
    """The index's PDF: the Rav's own (a warning when his DOCX is newer: ask him for a new PDF), else Word's export
    here (made when out of date), else None."""
    if os.path.exists(rav_pdf):
        if os.path.exists(docx_path) and os.path.getmtime(docx_path) > os.path.getmtime(rav_pdf):
            logger.warning("%s is newer than the Rav's PDF %s: his PDF is used; ask him for a new one",
                           docx_path, rav_pdf)
        return rav_pdf
    return word_pdf(docx_path, pdf_path)


def word_pdf(docx_path: str = DOCX, pdf_path: str = PDF):
    """Word's PDF of the index, made by Word when out of date; None without one."""
    if not os.path.exists(docx_path):
        logger.warning("no %s: volume 1 without מפתח הערכים", docx_path)
        return None
    if os.path.exists(pdf_path) and os.path.getmtime(pdf_path) >= os.path.getmtime(docx_path):
        return pdf_path
    try:
        import win32com.client  # pywin32
    except ImportError:
        logger.warning("%s is out of date and Word (pywin32) is not here: volume 1 without מפתח הערכים", pdf_path)
        return None
    tmp = tempfile.mkdtemp(prefix="milon_index_")
    copy, out = os.path.join(tmp, "index.docx"), os.path.join(tmp, "index.pdf")
    shutil.copyfile(docx_path, copy)            # Word works on a copy: the original is not touched or locked
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(os.path.abspath(copy), False, True)   # ConfirmConversions, ReadOnly
        doc.ExportAsFixedFormat(os.path.abspath(out), 17)              # wdExportFormatPDF
        doc.Close(0)
    finally:
        word.Quit()
    shutil.copyfile(out, pdf_path)
    shutil.rmtree(tmp, ignore_errors=True)
    logger.info("Word exported %s", pdf_path)
    return pdf_path


def first_number(path):
    """The number Word printed on the index's first page (its header or footer band, 80pt), or None: the contents
    line "מפתח הערכים" shows it (docs/plan-front-matter.md R6)."""
    import pymupdf as fitz
    if not path or not os.path.exists(path):
        return None
    with fitz.open(path) as idx:
        h = idx[0].rect.height
        nums = [int(w[4]) for w in idx[0].get_text("words") if w[4].isdigit() and (w[1] < 80 or w[3] > h - 80)]
    return nums[0] if nums else None


def pages_added(index_count: int) -> int:
    """The pages the index takes in volume 1: its own, and a blank one when they are odd."""
    return index_count + index_count % 2


def front_pages(aux: str) -> int:
    """The pages before the index: volume 1's front (its title page and the rest of פתיחה, padded to an even count),
    milon.aux's \\milonfrontpages (docs/plan-front-matter.md R7); OPENING_PAGES when the aux has none."""
    import re
    if aux and os.path.exists(aux):
        with open(aux, encoding="utf-8", errors="replace") as f:
            m = re.findall(r"\\gdef\s*\\milonfrontpages\{(\d+)\}", f.read())
        if m:
            return int(m[-1])
    return OPENING_PAGES


def add(volume_pdf: str, index_pdf: str, after: int = OPENING_PAGES) -> int:
    """Put the index's pages into volume_pdf after its first `after` pages (its front); returns how many pages were
    added."""
    import pymupdf as fitz
    vol, idx = fitz.open(volume_pdf), fitz.open(index_pdf)
    assert vol.page_count > after, volume_pdf
    w, h = vol[0].rect.width, vol[0].rect.height
    out = fitz.open()
    out.insert_pdf(vol, from_page=0, to_page=after - 1)
    for k in range(idx.page_count):
        src = idx[k].rect
        s = min(w / src.width, h / src.height)
        dw, dh = src.width * s, src.height * s
        page = out.new_page(width=w, height=h)
        page.show_pdf_page(fitz.Rect((w - dw) / 2, (h - dh) / 2, (w + dw) / 2, (h + dh) / 2), idx, k)
    if idx.page_count % 2:
        out.new_page(width=w, height=h)
    out.insert_pdf(vol, from_page=after, to_page=vol.page_count - 1)
    added = pages_added(idx.page_count)
    tmp = volume_pdf + ".tmp"
    out.save(tmp)
    out.close()
    vol.close()
    os.replace(tmp, volume_pdf)
    logger.info("%s: מפתח הערכים's %d pages after page %d (%d added)", volume_pdf, idx.page_count, after, added)
    return added
