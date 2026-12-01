from __future__ import annotations

from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def set_table_row_cant_split(row) -> None:
    """Prevents a table row from splitting across two pages."""
    trPr = row._tr.get_or_add_trPr()
    cantSplit = OxmlElement("w:cantSplit")
    trPr.append(cantSplit)


def set_repeat_table_header(row) -> None:
    """Repeats table header on top of subsequent pages if table splits."""
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    trPr.append(tblHeader)


def prevent_orphan_heading(paragraph) -> None:
    """Ensures heading stays with the subsequent paragraph rather than lingering at page bottom."""
    paragraph.paragraph_format.keep_with_next = True


def set_cell_background(cell, color_hex: str) -> None:
    """Sets background shading of a docx table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tcPr.append(shd)


def set_cell_margins(cell, top: int = 100, bottom: int = 100, left: int = 150, right: int = 150) -> None:
    """Sets internal padding (in twips/dxa) for a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    for previous in list(tcPr.findall(qn("w:tcMar"))):
        tcPr.remove(previous)
    tcMar = OxmlElement("w:tcMar")
    for m_name, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m_name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)
