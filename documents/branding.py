from __future__ import annotations

from docx.shared import Inches


def ensure_letterhead_margins(doc) -> None:
    """Ensures margins match the official Nirmaan letterhead specifications.

    Preserves top margin so company logo/header is clear, and bottom margin for office details.
    """
    for section in doc.sections:
        # Standard letterhead margins: 1.2 inch top (for logo), 1.0 inch bottom (for footer), 0.75 left/right
        section.top_margin = Inches(1.2)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
        section.different_first_page_header_footer = False
