"""Final client-ready layout applied to a rendering copy after final review."""
import re
from docx.shared import Pt, Twips
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.table import Table
from documents.pe_formatting import (
    format_paragraph, format_table, keep_small_table_together,
    remove_empty_cell_paragraphs,
)
from services.quotation_polish import normalise_text

LABELS=r'(?:Make|Type|Material|MOC|Flow|Head|Capacity|Size|Includes|Model|Motor Make|Spacing|Length|Operation|Media|Speed|Housing|Wiring|Valves|Header|Accessories|Remarks)'
SCOPE_TITLE = re.compile(
    r'(?:\d+(?:\.\d+)*[.)]?\s+)?(?:equipment\s+)?(?:scope of supply|supply scope)'
    r'(?:\s+(?:for\s+.+|[&/]\s*technical specifications))?\s*[.:]?',
    re.I,
)
SPEC_LINE = re.compile(r'^[^:\n]{1,45}:')
INLINE_SPEC = re.compile(
    r'[ \t]+(?=(?:(?:motor|blower|basket)\s+)?(?:Make|Type|MOC|Model)\s*:|'
    r'(?:rated\s+|design\s+)?Flow\s*:|Sludge handling capacity\s*:)'
    r'|[ \t]*[;•][ \t]*(?=[\w /()-]+:)'
    r'|[ \t]*,[ \t]*(?=(?:(?:motor|blower|basket)\s+)?(?:Make|Type|MOC|Model|Material|Flow|Head|Capacity|Size)\s*:)',
    re.I,
)
# Vendor "Make- Vasu" / "Flow – 6.5" labels written with a dash instead of a colon.
DASH_LABEL = re.compile(r'(?<![\w-])((?:motor\s+)?(?:Make|MOC|Model|Flow|Head|Capacity|Material))[ \t]*[-–][ \t]*(?=\S)', re.I)


def _tidy_spec(text):
    """Space and label vendor shorthand without changing any value."""
    lines = []
    for line in text.splitlines():
        line = DASH_LABEL.sub(lambda m: m.group(1) + ': ', line)
        line = re.sub(r'(?<=[A-Za-z)]),(?=[A-Za-z(\d])|(?<=\d),(?=[A-Za-z(])', ', ', line)
        line = re.sub(r'(?<=[A-Za-z])\((?=[A-Za-z])', ' (', line)
        line = re.sub(r'(?<=[A-Za-z]\))(?=[A-Za-z])', ' ', line)
        line = re.sub(r'(?<=\d)(?=m[3³]/)', ' ', line)
        line = re.sub(r'[ \t]*@[ \t]*(?=\d)', ' @ ', line)
        lines.append(line)
    # The house style keeps "… with …" on the item-name line.
    return '\n'.join(lines)


def _spec_lines(source):
    # Start looking for inline fields after any label already leading this line.
    line = source.strip()
    label = SPEC_LINE.match(line)
    start = label.end() if label and len(label.group().split()) <= 3 else 0
    # A heading followed by an inline Make or Type is a title and its first detail.
    if label and re.search(r'\b(?:pump|screen|meter|tank|filter|blower)\s+(?:make|type):$', label.group(), re.I):
        start = 0
    parts = INLINE_SPEC.split(line[start:])
    parts[0] = line[:start] + parts[0]
    return parts


def is_scope_header(serial, specification, quantity, in_scope=False):
    """True for a Sr. No. | Equipment Specification | Quantity header row."""
    serial, specification, quantity = (' '.join(text.casefold().split()) for text in (serial, specification, quantity))
    named_equipment = bool(re.search(r'\bequip(?:m?ent|ement|iment)?\b', specification))
    generic_description = re.fullmatch(r'(?:item(?:s| description)?|particulars|description(?: of items)?|(?:technical )?specifications?|details)', specification)
    return bool(re.fullmatch(r'(?:s[rl]?\.?\s*no\.?|sr\.?|sl\.?|serial(?:\s*(?:no\.?|number))?|no\.?|#)', serial)
                and (named_equipment or (in_scope and generic_description))
                and re.fullmatch(r'(?:qty\.?|quantity|qnty\.?|nos?\.?)(?:\s*\(\s*(?:nos?\.?|units?)\s*\))?', quantity))


def _scope_header(table, in_scope=False):
    if len(table.columns) != 3:
        return None
    for index, row in enumerate(list(table.rows)[:2]):
        if index:
            caption = next((cell.text.strip() for cell in table.rows[0].cells if cell._tc.grid_span == 3), '')
            if not caption:
                break
            in_scope = in_scope or bool(SCOPE_TITLE.fullmatch(caption))
        cells = row.cells
        if len(cells) != 3 or any(c._tc.grid_span != 1 for c in cells):
            continue
        if is_scope_header(*(c.text for c in cells), in_scope=in_scope):
            return index
    return None


def _format_scope_table(table, header_index, available):
    titles = ('Sr. No.', 'Equipment Technical Specifications', 'Quantity')
    for cell, title in zip(table.rows[header_index].cells, titles):
        if cell.text != title:
            cell.text = title
    header_rows = set(range(header_index + 1))
    for index in header_rows:
        properties = table.rows[index]._tr.get_or_add_trPr()
        if properties.find(qn('w:tblHeader')) is None:
            properties.append(OxmlElement('w:tblHeader'))
    format_table(table, header_rows=header_rows, keep_body_bold=True)
    # Scale the sample's column proportions to the quotation's printable width.
    total_twips = round(available / 635)
    serial_width = round(total_twips * 600 / 9026)
    quantity_width = round(total_twips * 1300 / 9026)
    widths = [Twips(width) for width in (serial_width, total_twips - serial_width - quantity_width, quantity_width)]
    for column, width in zip(table.columns, widths):
        column.width = width
    table_width = table._tbl.tblPr.find(qn('w:tblW'))
    table_width.set(qn('w:type'), 'dxa')
    table_width.set(qn('w:w'), str(total_twips))
    for row in table.rows:
        row.height = None
        seen = set()
        for column, cell in enumerate(row.cells):
            if cell._tc in seen:
                continue
            seen.add(cell._tc)
            cell.width = sum(widths[column:column + cell._tc.grid_span])


def polish_document(doc, scope_only=False):
    def paragraph(p,heading=False):
        if not p._p.xpath('.//w:drawing | .//w:pict | .//w:hyperlink | .//w:fldChar | .//w:fldSimple'):
            for r in p.runs:r.text=normalise_text(r.text)
        # Final language review preserves the quotation's typography and cover
        # spacing. It must not replace the Plant style with a generic layout.
        if heading:
            from documents.pe_formatting import BLUE
            for r in p.runs:
                r.font.color.rgb=BLUE
                r.underline=True
                r.bold=True
        props=p._p.get_or_add_pPr()
        for border in list(props.findall(qn('w:pBdr'))):props.remove(border)
    def table(t, available=None, in_scope=False):
        headers=' '.join(c.text for c in t.rows[0].cells).casefold() if t.rows else ''
        scope_header = _scope_header(t, in_scope)
        equipment = scope_header is not None
        if scope_only and not equipment:
            for row in t.rows:
                for c in row.cells:
                    for nested in c.tables:
                        table(nested, c.width, in_scope)
            return
        work='civil work' in headers or 'work description' in headers
        if equipment:
            section = doc.sections[0]
            width = available or section.page_width - section.left_margin - section.right_margin
            _format_scope_table(t, scope_header, width)
        elif len(t.columns)==3 and work:
            titles=['No.','Work Description','Quantity']
            for c,title in zip(t.rows[0].cells,titles):c.text=title
            available=available or (doc.sections[0].page_width-doc.sections[0].left_margin-doc.sections[0].right_margin)
            for col,weight in zip(t.columns,[.09,.76,.15]):col.width=int(available*weight)
            for row in t.rows:
                for ci,c in enumerate(row.cells):c.width=t.columns[ci].width
        props=t._tbl.tblPr
        borders=props.find(qn('w:tblBorders'))
        if borders is not None and not equipment:
            for edge in borders:edge.set(qn('w:color'),'D9D9D9');edge.set(qn('w:sz'),'4')
        seen=set()
        for ri,row in enumerate(t.rows):
            header=bool(row._tr.xpath('./w:trPr/w:tblHeader'))
            for ci,c in enumerate(row.cells):
                if c._tc in seen:continue
                seen.add(c._tc)
                description = ((equipment or work) and ri > 0 and not header and ci == 1 and c._tc.grid_span == 1
                               and not c._tc.xpath('.//w:tbl | .//w:drawing | .//w:pict | .//w:object | .//w:hyperlink | .//w:fldChar | .//w:fldSimple'))
                if description:
                    text=normalise_text(c.text)
                    if equipment:
                        text=_tidy_spec(text)
                    else:
                        text=re.sub(r'(?<!\n)\s*(?=\b'+LABELS+r'\s*:)', '\n',text).strip()
                    lines = [line.strip() for source in text.splitlines()
                             for line in (_spec_lines(source) if equipment else [source])
                             if line.strip()]
                    c.text=''
                    for i,line in enumerate(lines):
                        p=c.paragraphs[0] if i==0 else c.add_paragraph()
                        p.clear()
                        run=p.add_run(line)
                        run.bold=i==0 and not SPEC_LINE.match(line)
                if ri>0 and not header and (equipment or work) and ci==2 and c._tc.grid_span==1 and not c.text.strip():c.text='—'
                remove_empty_cell_paragraphs(c)
                c.vertical_alignment=WD_ALIGN_VERTICAL.CENTER
                for index, p in enumerate(c.paragraphs):
                    paragraph(p)
                    for r in p.runs:
                        r.font.name='Times New Roman'
                        fonts=r._r.get_or_add_rPr().get_or_add_rFonts()
                        for key in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+key),'Times New Roman')
                        r.font.size=Pt(12)
                    p.paragraph_format.space_before=Pt(0)
                    if equipment and not c.tables:
                        after = (1 if index == 0 else 0.75) if description else 2
                        p.paragraph_format.space_after = Pt(after)
                    else:
                        p.paragraph_format.space_after=Pt(0)
                    p.paragraph_format.line_spacing=1
                    if equipment or work:p.alignment=WD_ALIGN_PARAGRAPH.LEFT if ci==1 and not header else WD_ALIGN_PARAGRAPH.CENTER
                    for r in p.runs:
                        if header:r.bold=True
                        elif re.match(r'^'+LABELS+r'\s*:',p.text,re.I):r.bold=False
                for nested in c.tables:table(nested,c.width,in_scope or equipment)
        keep_small_table_together(t)
    in_scope = False
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            table(block, in_scope=in_scope)
            continue
        style_name = block.style.name if block.style is not None else ''
        heading = (block.text.startswith('Subject:') or style_name in {'Title', 'Subtitle'}
                   or style_name.startswith('Heading')
                   or any(run.font.size and run.font.size.pt >= 14 for run in block.runs))
        if SCOPE_TITLE.fullmatch(block.text.strip()):
            in_scope = True
            format_paragraph(block, 'section')
        elif heading:
            in_scope = False
        if not scope_only:
            paragraph(block, heading)
    return doc
