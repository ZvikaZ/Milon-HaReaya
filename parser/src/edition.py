"""The 7th edition's mark (the Rav's round 15, ledger 15.4).

The legend "גופן זה מציין ערך מחודש במהדורה השביעית" opens the list of names in the appendices; in the Rav's Word
it and ten of the names are green (w:color 70AD47), the legend in Calibri Light: the font the index of entries
marks its 7th edition's lines with, printed black ("זה יישאר בגופן הזה בשחור", 10.8). So a run Word shows in that
green or in Calibri Light is the 7th edition's: the parse puts its text between bidi.SEVEN and bidi.SEVEN_END, texer
prints it in Calibri Light (\\milonseven), and the readers that drop bidi's marks drop these too.
"""
from typing import Optional

from bidi import SEVEN, SEVEN_END

GREEN = "70AD47"
FONT = "Calibri Light"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _color(run) -> Optional[str]:
    """The run's colour: its own, else its character style's (up its basedOn chain)."""
    rpr = run._r.find(W + "rPr")
    c = rpr.find(W + "color") if rpr is not None else None
    if c is not None:
        return c.get(W + "val")
    style = run.style if run.style is not None and run.style.type == 2 else None   # WD_STYLE_TYPE.CHARACTER
    while style is not None:
        srpr = style.element.find(W + "rPr")
        c = srpr.find(W + "color") if srpr is not None else None
        if c is not None:
            return c.get(W + "val")
        style = style.base_style
    return None


def is_new(run, font: Optional[str]) -> bool:
    """A run of the 7th edition's: green, or in Calibri Light (font: the resolver's, as Word shows it)."""
    return (font or "").lower() == FONT.lower() or (_color(run) or "").upper() == GREEN


def mark(text: str) -> str:
    """The text between the marks, if it holds more than spaces."""
    return SEVEN + text + SEVEN_END if text.strip() else text
