from __future__ import annotations

from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

# Nirmaan WaterTech Brand Palette
COLOR_PRIMARY_HEX = "004B87"      # Deep Industrial Navy
COLOR_SECONDARY_HEX = "00A3E0"    # Process Water Cyan
COLOR_DARK_HEX = "1E293B"         # Charcoal Body
COLOR_MUTED_HEX = "64748B"        # Slate Gray
COLOR_LIGHT_BG_HEX = "F1F5F9"     # Light Table Header Tint

COLOR_PRIMARY = RGBColor(0, 75, 135)
COLOR_SECONDARY = RGBColor(0, 163, 224)
COLOR_DARK = RGBColor(30, 41, 59)
COLOR_MUTED = RGBColor(100, 116, 139)

FONT_FAMILY = "Times New Roman"


def apply_heading_style(paragraph, level: int = 1) -> None:
    """Applies standardized Nirmaan WaterTech styling to a heading."""
    paragraph.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True
    paragraph.style = "Heading 1" if level == 1 else "Heading 2"
    for run in paragraph.runs:
        run.font.name = FONT_FAMILY
        run.font.bold = True
        run.font.underline = True
        if level == 1:
            run.font.size = Pt(16)
            run.font.color.rgb = COLOR_PRIMARY
        elif level == 2:
            run.font.size = Pt(14)
            run.font.color.rgb = COLOR_PRIMARY
        else:
            run.font.size = Pt(10.5)
            run.font.color.rgb = COLOR_DARK


def apply_body_style(paragraph, bold: bool = False, italic: bool = False, size_pt: float = 10.0) -> None:
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.line_spacing = 1.15
    for run in paragraph.runs:
        run.font.name = FONT_FAMILY
        run.font.size = Pt(size_pt)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = COLOR_DARK
