"""Convert an old Word .doc to .docx with Word itself (COM).

    uv run python qa/doc2docx.py <in.doc> <out.docx>

Used for the front matter of the web book: input_dict/פתיחה.doc -> input_dict/פתיחה.docx (the DOCX is gitignored,
it holds the book's text). Needs Microsoft Word and pywin32. Word works on a copy; the original isn't touched.
"""
import os
import shutil
import sys
import tempfile


def convert(src: str, dst: str) -> None:
    import win32com.client  # pywin32

    tmp = tempfile.mkdtemp(prefix="milon_doc2docx_")
    work = os.path.join(tmp, "in" + os.path.splitext(src)[1])
    shutil.copyfile(src, work)
    out = os.path.join(tmp, "out.docx")
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(os.path.abspath(work), False, True)  # ConfirmConversions, ReadOnly
        doc.SaveAs2(os.path.abspath(out), 16)  # wdFormatXMLDocument
        doc.Close(0)
    finally:
        word.Quit()
    shutil.copyfile(out, dst)
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    convert(sys.argv[1], sys.argv[2])
    print("wrote", sys.argv[2])


if __name__ == "__main__":
    main()
