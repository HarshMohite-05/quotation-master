"""Fixed NWTS outer structure with manually authored miscellaneous content."""
from copy import deepcopy
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import re
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm, Inches
from documents.manual_commercial import generate as commercial_base, fill_table, text, amount_display
from documents.pagination import set_cell_margins, set_repeat_table_header, set_table_row_cant_split
from documents.tables import apply_table_grid
from services.text_formatting import format_volume_units

_agreement_file = Path(__file__).resolve().parents[1] / 'assets/reference/miscellaneous_agreement.json'
if _agreement_file.is_file():
    AGREEMENT_DEFAULTS = json.loads(_agreement_file.read_text(encoding='utf-8'))
else:
    # Private reference documents are supplied separately in a source-only install.
    from config.settings import agreement_terms
    AGREEMENT_DEFAULTS = agreement_terms()
BLOCK_TYPES = ['Paragraph', 'Heading / Subtitle', 'Bullet Points', 'Numbered List', 'Table', 'Image', 'Blank Space']

COMMERCIAL_ORDER = [
    'Taxes',
    'Transportation',
    'Packaging and Forwarding',
    'Erection, Commissioning & Supervision',
    'Payment Terms',
    'Delivery',
    'Validity',
    'Standard Warranty',
    'Installation',
    'Extended Warranty',
]

AGREEMENT_ORDER = [
    'Variation / Addition in Scope of Work',
    'Commissioning',
    'Operating Personnel',
    'Acceptance of Treatment Plant',
    'Warranty of Equipment',
    'Warehousing Charges',
    'Excess Materials',
    'Force Majeure',
    'Consequential Damages',
    'General',
]

# White, Background 1, Darker 25%: Office theme background1 with BF shade.
_HEADER_BG = 'BFBFBF'


def sort_commercial_terms(terms: list[dict[str, str]]) -> list[dict[str, str]]:
    def sort_key(t):
        title = t.get('title', '').strip()
        if title in COMMERCIAL_ORDER:
            return (0, COMMERCIAL_ORDER.index(title))
        return (1, 0)
    return sorted(terms, key=sort_key)


def sort_agreement_terms(agreements: list[dict[str, str]]) -> list[dict[str, str]]:
    def sort_key(a):
        title = a.get('title', '').strip()
        if title in AGREEMENT_ORDER:
            return (0, AGREEMENT_ORDER.index(title))
        return (1, 0)
    return sorted(agreements, key=sort_key)


def misc_amount_display(value):
    return amount_display(value)


def validate(data):
    for key, label in [('number', 'Quotation Number'), ('date', 'Date'), ('client', 'Client Name'),
                       ('address', 'Client Address'), ('site', 'Site Name'), ('attention', 'Attention Name'),
                       ('plant', 'Subject')]:
        if not str(data.get(key, '')).strip():
            raise ValueError(label + ' is required.')
    if not isinstance(data['date'], date):
        try:
            date.fromisoformat(str(data['date']))
        except ValueError:
            raise ValueError('Choose a valid quotation date.')
    if data.get('pricing_enabled'):
        if not data.get('rows'):
            raise ValueError('At least one pricing row is required.')
        for row in data['rows']:
            if not row.get('description', '').strip():
                raise ValueError('Pricing Description is required.')
            amount_display(row.get('amount', ''))
    for block in data.get('blocks', []):
        if block.get('type') not in BLOCK_TYPES:
            raise ValueError('Unknown content block type.')
        if block['type'] == 'Table':
            headers, rows = block.get('headers', []), block.get('cells', [])
            if not headers or not rows or any(not str(h).strip() for h in headers) or any(len(r) != len(headers) for r in rows) or not any(str(c).strip() for r in rows for c in r):
                raise ValueError('Custom tables need column names and at least one populated row.')
        if block['type'] == 'Image' and not block.get('path'):
            raise ValueError('Upload an image or remove the empty image block.')
    if data.get('image_enabled') and not data.get('image', {}).get('path'):
        raise ValueError('Upload the introduction image or disable Add Image.')
    for flag, key, name in [('terms_enabled', 'terms', 'Commercial Terms'), ('agreement_enabled', 'agreements', 'Agreement Terms')]:
        if data.get(flag):
            terms_list = data.get(key, [])
            if not terms_list:
                raise ValueError(f'At least one {name} clause is required when enabled.')
            for term in terms_list:
                if not term.get('title', '').strip() or not term.get('text', '').strip():
                    raise ValueError(f'Selected {name} need a heading and details.')


def normalize(snapshot, *, check=True):
    result = deepcopy(snapshot)
    data = result.get('manual_miscellaneous', {})
    if check:
        validate(data)
    result.update(
        quotation_number=data.get('number', snapshot.get('quotation_number')),
        date=str(data.get('date', snapshot.get('date'))),
        subject=data.get('plant', snapshot.get('subject')),
        introduction=data.get('introduction', ''),
        signatory={**snapshot.get('signatory', {}),
                   'name': data.get('signatory_name', snapshot.get('signatory', {}).get('name', '')),
                   'email': data.get('signatory_email', snapshot.get('signatory', {}).get('email', 'info@nirmaanwatertech.com'))},
        customer={
            'company_name': data.get('client', ''),
            'address': data.get('address', ''),
            'site_name': data.get('site', ''),
            'contact_person': data.get('attention', ''),
        },
        pricing_items=[],
        terms=sort_commercial_terms(data.get('terms', [])) if data.get('terms_enabled') else [],
        agreement_terms=sort_agreement_terms(data.get('agreements', [])) if data.get('agreement_enabled') else [],
    )
    return result


def _apply_header_shading(cell):
    """Apply White, Background 1, Darker 25% background to a table header cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn('w:shd'))
    if shd is None:
        shd = OxmlElement('w:shd')
        tcPr.append(shd)
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), _HEADER_BG)
    shd.set(qn('w:themeFill'), 'background1')
    shd.set(qn('w:themeFillShade'), 'BF')


def _misc_fill_table(doc_table, headers, rows, fractions, *, available_width, bold_first=False, amounts=False):
    """Build a properly styled table for the Miscellaneous Quotation.

    Styling spec:
    - All borders: black, single
    - Header bg: White Background 1 Darker 25% (BFBFBF)
    - Header text: 12pt bold centred
    - Row height: 0.77 cm exact for single-line rows; AT_LEAST for wrapped
    - Cell padding: top/bottom=70 twips, left/right=120 twips
    - Vertical alignment: center
    """
    from documents.manual_commercial import fits_single_line
    apply_table_grid(doc_table)

    # Table-level borders
    tblPr = doc_table._tbl.tblPr
    borders = tblPr.find(qn('w:tblBorders'))
    if borders is None:
        borders = OxmlElement('w:tblBorders')
        tblPr.append(borders)
    for edge in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
        b = borders.find(qn('w:' + edge))
        if b is None:
            b = OxmlElement('w:' + edge)
            borders.append(b)
        b.set(qn('w:val'), 'single')
        b.set(qn('w:sz'), '6')
        b.set(qn('w:color'), '000000')

    doc_table.autofit = False
    doc_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    w_val = round(available_width / 635)
    tblPr.find(qn('w:tblW')).set(qn('w:w'), str(w_val))
    tblPr.find(qn('w:tblW')).set(qn('w:type'), 'dxa')
    for col, frac in zip(doc_table.columns, fractions):
        col.width = int(available_width * frac)

    # Remove all existing data rows, keep header row only
    for row in list(doc_table.rows)[1:]:
        doc_table._tbl.remove(row._tr)
    for _ in rows:
        doc_table.add_row()

    all_value_rows = [headers] + list(rows)
    for row_idx, (row, values) in enumerate(zip(doc_table.rows, all_value_rows)):
        is_header = row_idx == 0
        single_line = all(
            fits_single_line(
                value,
                doc_table.columns[ci].width / 12700 - 12,
                bold=is_header or (bold_first and ci == 0),
            )
            for ci, value in enumerate(values)
        ) and not (amounts and not is_header)
        row.height = Cm(0.77)
        row.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY if single_line else WD_ROW_HEIGHT_RULE.AT_LEAST

        if sum(len(str(v)) for v in values) < 1800:
            set_table_row_cant_split(row)

        for ci, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = doc_table.columns[ci].width
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

            # Cell borders
            tcPr = cell._tc.get_or_add_tcPr()
            for old in list(tcPr.findall(qn('w:tcBorders'))):
                tcPr.remove(old)
            cb = OxmlElement('w:tcBorders')
            for edge in ['top', 'left', 'bottom', 'right']:
                be = OxmlElement('w:' + edge)
                for attr, val in [('val', 'single'), ('sz', '6'), ('space', '0'), ('color', '000000')]:
                    be.set(qn('w:' + attr), val)
                cb.append(be)
            tcPr.append(cb)

            set_cell_margins(cell, top=70, bottom=70, left=120, right=120)

            if is_header:
                _apply_header_shading(cell)

            # Remove extra paragraphs
            for extra in list(cell.paragraphs)[1:]:
                cell._tc.remove(extra._p)

            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.right_indent = Pt(0)
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.keep_with_next = is_header
            p.paragraph_format.keep_together = True

            if is_header:
                # Header: 12pt bold centred
                text(p, str(value), bold=True, size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
            elif amounts and ci == 2 and not is_header:
                # Amount cell: formatted value + words
                formatted, words = misc_amount_display(value)
                text(p, formatted, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
                wp = cell.add_paragraph()
                text(wp, words, size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
                wp.paragraph_format.space_before = Pt(0)
                wp.paragraph_format.space_after = Pt(0)
            else:
                # Body alignment rules
                is_numeric = re.fullmatch(r'[+-]?\d[\d,]*(?:\.\d+)?', str(value).strip()) is not None
                if bold_first and ci == 0:
                    alignment = WD_ALIGN_PARAGRAPH.LEFT
                    bold = True
                elif amounts and ci == 0:
                    # Sr. No.
                    alignment = WD_ALIGN_PARAGRAPH.CENTER
                    bold = False
                elif is_numeric:
                    alignment = WD_ALIGN_PARAGRAPH.CENTER
                    bold = False
                else:
                    alignment = WD_ALIGN_PARAGRAPH.LEFT
                    bold = False
                text(p, str(value), bold=bold, size=12, alignment=alignment)

    set_repeat_table_header(doc_table.rows[0])
    return doc_table


def generate(data, template_path=None, seal_path=None):
    # Normalize the rendering copy; keep saved/user-entered draft data intact.
    def formatted(value):
        if isinstance(value, str):
            return format_volume_units(value)
        if isinstance(value, list):
            return [formatted(item) for item in value]
        if isinstance(value, dict):
            return {key: item if key in {'path', 'id', 'col_ids', 'row_ids', 'amount'} else formatted(item)
                    for key, item in value.items()}
        return value
    data = formatted(data)
    validate(data)
    q_date = date.fromisoformat(str(data['date'])) if not isinstance(data['date'], date) else data['date']
    seed = {
        **data,
        'include_site': True,
        'include_attention': True,
        'date': q_date,
        'rows': [{'description': 'placeholder', 'amount': '0'}],
        'terms': [],
        'columns': [],
        'format_version': 3,
    }
    doc = Document(BytesIO(commercial_base(seed, template_path=template_path, seal_path=seal_path)))
    body = doc._element.body
    salutation = next(p for p in doc.paragraphs if p.text == 'Dear Sir,')
    closing = next(p for p in doc.paragraphs if p.text == 'For,')
    current = salutation._p.getnext()
    while current is not None and current is not closing._p:
        following = current.getnext()
        body.remove(current)
        current = following

    # Replace inherited empty template paragraphs with explicit spacing.
    # Keep all artwork and intentional content; this applies only to Miscellaneous.
    for p in list(doc.paragraphs):
        if p._p is salutation._p:
            break
        if not p.text.strip() and not p._p.xpath('.//w:drawing | .//w:pict | .//w:br'):
            p._p.getparent().remove(p._p)
        else:
            fmt = p.paragraph_format
            fmt.space_before = Pt(0)
            fmt.space_after = Pt(0)
            fmt.line_spacing = 1
            fmt.left_indent = Pt(0)
            fmt.right_indent = Pt(0)
            fmt.first_line_indent = Pt(0)
            fmt.keep_with_next = True
            if p.text == 'To,':
                fmt.space_before = Pt(8)
            elif p.text.startswith('Kind Attn'):
                fmt.space_before = Pt(8)
            elif p.text.startswith('Subject:'):
                fmt.space_before = Pt(14)
                fmt.space_after = Pt(10)
    salutation.paragraph_format.space_before = Pt(0)
    salutation.paragraph_format.space_after = Pt(8)
    closing_index = next(i for i, p in enumerate(doc.paragraphs) if p._p is closing._p)
    for p in doc.paragraphs[closing_index:]:
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1
        p.paragraph_format.left_indent = Pt(0)
        p.paragraph_format.first_line_indent = Pt(0)
        if p.text == 'Rakesh Savariya':
            p.paragraph_format.space_before = Pt(4)

    available_width = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin

    def paragraph(value='', heading=False, bold=False, italic=False, underline=False, size=12):
        """Insert a paragraph before the closing block. Headings use 14pt."""
        p = doc.add_paragraph()
        actual_size = 14 if heading else size
        text(p, value, bold=heading or bold, size=actual_size, blue=heading, underline=heading or underline)
        if heading:
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
        else:
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.left_indent = Pt(0)
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.keep_together = True
        p.paragraph_format.widow_control = True
        for run in p.runs:
            run.italic = italic
        closing._p.addprevious(p._p)
        return p

    def image(block):
        from PIL import Image as PILImage
        with PILImage.open(block['path']) as im:
            w, h = im.size
        p = paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(block['path'], width=min(available_width, Inches(6) * w / h))
        if block.get('caption'):
            p.paragraph_format.keep_with_next = True
            cap = paragraph(block['caption'])
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def custom_table(headers, rows, fractions):
        t = doc.add_table(rows=1, cols=len(headers))
        _misc_fill_table(t, headers, rows, fractions, available_width=available_width)
        preceding = closing._p.getprevious()
        if preceding is not None and preceding.tag == qn('w:p'):
            from docx.text.paragraph import Paragraph
            previous = Paragraph(preceding, doc._body)
            previous.paragraph_format.space_after = Pt(8)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        closing._p.addprevious(t._tbl)
        return t

    def add_spacing(before_pt=0, after_pt=10):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(before_pt)
        p.paragraph_format.space_after = Pt(after_pt)
        p.paragraph_format.line_spacing = Pt(0)
        closing._p.addprevious(p._p)
        return p

    def add_page_break():
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = Pt(0)
        p.add_run().add_break(WD_BREAK.PAGE)
        closing._p.addprevious(p._p)
        return p

    # ── ZONE A: Fixed Opening ──────────────────────────────────────────────────
    if data.get('introduction'):
        p_intro = paragraph(data['introduction'])
        p_intro.paragraph_format.space_after = Pt(10)
    if data.get('image_enabled') and data.get('image', {}).get('path'):
        image(data['image'])

    # Reserve the opening page for the introduction and optional image.
    if data.get('blocks'):
        add_page_break()

    # ── ZONE B: Flexible Middle Content ───────────────────────────────────────
    for block in data.get('blocks', []):
        kind = block.get('type')
        value = block.get('text', '')
        if kind == 'Paragraph':
            paragraph(value, bold=block.get('bold', False), italic=block.get('italic', False), underline=block.get('underline', False))
        elif kind == 'Heading / Subtitle':
            paragraph(value, heading=True)
        elif kind in ['Bullet Points', 'Numbered List']:
            for i, line in enumerate([s.strip() for s in value.splitlines() if s.strip()], 1):
                p_item = paragraph(('•\t' if kind == 'Bullet Points' else f'{i}.\t') + line)
                p_item.paragraph_format.space_after = Pt(4)
                p_item.paragraph_format.left_indent = Cm(.6)
                p_item.paragraph_format.first_line_indent = Cm(-.6)
                p_item.paragraph_format.tab_stops.clear_all()
                p_item.paragraph_format.tab_stops.add_tab_stop(Cm(.6), WD_TAB_ALIGNMENT.LEFT)
                p_item.alignment = WD_ALIGN_PARAGRAPH.LEFT
        elif kind == 'Table':
            headers = block.get('headers', [])
            cells = block.get('cells', [])
            fractions = [1.0 / len(headers)] * len(headers)
            custom_table(headers, cells, fractions)
        elif kind == 'Image' and block.get('path'):
            image(block)
        elif kind == 'Blank Space':
            p_space = paragraph()
            p_space.paragraph_format.space_after = Pt(12 * int(block.get('lines', 1)))

    # ── ZONE C: Fixed Ending — ONE page break, then continuous flow ───────────
    has_zone_c = (
        (data.get('pricing_enabled') and data.get('rows')) or
        (data.get('terms_enabled') and data.get('terms')) or
        (data.get('agreement_enabled') and data.get('agreements'))
    )

    if has_zone_c:
        # Single forced page break before all fixed ending sections
        add_page_break()

    # ── FINAL SECTION 1: Pricing ──────────────────────────────────────────────
    if data.get('pricing_enabled') and data.get('rows'):
        # Repeated Quotation Number & Date
        p_ref = doc.add_paragraph()
        p_ref.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_ref.paragraph_format.line_spacing = 1
        p_ref.paragraph_format.space_before = Pt(0)
        p_ref.paragraph_format.space_after = Pt(10)
        p_ref.paragraph_format.tab_stops.add_tab_stop(available_width, WD_TAB_ALIGNMENT.RIGHT)
        r_num = p_ref.add_run(data['number'])
        r_num.font.name = 'Times New Roman'
        r_num.font.size = Pt(12)
        r_num.bold = True
        formatted_date = q_date.strftime('%d/%m/%Y')
        r_date = p_ref.add_run(f'\tDate: {formatted_date}')
        r_date.font.name = 'Times New Roman'
        r_date.font.size = Pt(12)
        r_date.bold = True
        closing._p.addprevious(p_ref._p)

        # Repeated Client Information
        for val in ['To,', data['client'], data['address']] + ([f"Site: {data['site']}"] if data.get('site') else []):
            p_c = doc.add_paragraph()
            p_c.paragraph_format.space_before = Pt(0)
            p_c.paragraph_format.space_after = Pt(0)
            text(p_c, val, bold=True)
            closing._p.addprevious(p_c._p)

        if data.get('attention'):
            p_attn = doc.add_paragraph()
            p_attn.paragraph_format.space_before = Pt(10)
            p_attn.paragraph_format.space_after = Pt(10)
            text(p_attn, f"Kind Attn’.: {data['attention']}", bold=True)
            closing._p.addprevious(p_attn._p)

        # Repeated Salutation
        p_dear = doc.add_paragraph()
        p_dear.paragraph_format.space_before = Pt(10)
        p_dear.paragraph_format.space_after = Pt(8)
        text(p_dear, 'Dear Sir,')
        closing._p.addprevious(p_dear._p)

        # Fixed Pricing Introduction
        p_pr_intro = doc.add_paragraph()
        p_pr_intro.paragraph_format.space_before = Pt(0)
        p_pr_intro.paragraph_format.space_after = Pt(10)
        text(p_pr_intro, 'Please find the below pricing for your requirement:')
        closing._p.addprevious(p_pr_intro._p)

        # Price Table — uses _misc_fill_table for consistent styling
        t_price = doc.add_table(rows=1, cols=3)
        _misc_fill_table(
            t_price,
            ['Sr. No.', 'Description', 'Amount'],
            [[i, r['description'], r['amount']] for i, r in enumerate(data['rows'], 1)],
            [0.12, 0.52, 0.36],
            available_width=available_width,
            amounts=True,
        )
        t_price.alignment = WD_TABLE_ALIGNMENT.CENTER
        closing._p.addprevious(t_price._tbl)

    # ── FINAL SECTION 2: Commercial Terms (continues naturally, no page break) ─
    if data.get('terms_enabled') and data.get('terms'):
        p_ct = doc.add_paragraph()
        text(p_ct, 'Commercial Terms', bold=True, size=14, blue=True, underline=True)
        p_ct.paragraph_format.space_before = Pt(14)
        p_ct.paragraph_format.space_after = Pt(8)
        p_ct.paragraph_format.keep_with_next = True
        closing._p.addprevious(p_ct._p)

        sorted_terms = sort_commercial_terms(data['terms'])
        t_terms = doc.add_table(rows=1, cols=2)
        _misc_fill_table(
            t_terms,
            ['Terms', 'Details'],
            [[t['title'], t['text']] for t in sorted_terms],
            [0.32, 0.68],
            available_width=available_width,
            bold_first=True,
        )
        t_terms.alignment = WD_TABLE_ALIGNMENT.CENTER
        closing._p.addprevious(t_terms._tbl)

    # ── FINAL SECTION 3: Agreement Terms (continues naturally, no page break) ──
    if data.get('agreement_enabled') and data.get('agreements'):
        p_at = doc.add_paragraph()
        text(p_at, 'Agreement Terms', bold=True, size=14, blue=True, underline=True)
        p_at.paragraph_format.space_before = Pt(14)
        p_at.paragraph_format.space_after = Pt(6)
        p_at.paragraph_format.keep_with_next = True
        closing._p.addprevious(p_at._p)

        sorted_agreements = sort_agreement_terms(data['agreements'])
        for term in sorted_agreements:
            p_head = doc.add_paragraph()
            text(p_head, term['title'], bold=True, size=12)
            p_head.paragraph_format.space_before = Pt(10)
            p_head.paragraph_format.space_after = Pt(3)
            p_head.paragraph_format.keep_with_next = True
            closing._p.addprevious(p_head._p)

            p_body = doc.add_paragraph()
            text(p_body, term['text'], size=12)
            p_body.paragraph_format.space_before = Pt(0)
            p_body.paragraph_format.space_after = Pt(8)
            p_body.paragraph_format.widow_control = True
            p_body.paragraph_format.keep_together = True
            closing._p.addprevious(p_body._p)

    # Spacing before closing block
    closing.paragraph_format.space_before = Pt(16)

    # Same writing conventions as every quotation: "/" spacing, 10,000, 1 Lot, units, punctuation.
    from services.consistency import apply_to_document
    apply_to_document(doc)
    doc.core_properties.identifier = 'nirmaan-miscellaneous-v1'
    out = BytesIO()
    doc.save(out)
    return out.getvalue()
