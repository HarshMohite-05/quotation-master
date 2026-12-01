"""Plant-only document typography and table layout standards."""
import re
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BLUE = RGBColor(0x1A, 0x6C, 0xA8)
TABLE_HEADER_FILL = 'D9D9D9'
TABLE_BORDER_COLOR = '999999'


def format_paragraph(p, role='body'):
    size={'subject':14,'section':16,'subheading':14}.get(role,12)
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER if role=='subject' else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing=1
    p.paragraph_format.keep_together=True
    if role in {'section','subheading'}:
        p.paragraph_format.keep_with_next=True
        p.paragraph_format.space_before=Pt(9 if role=='section' else 7)
        p.paragraph_format.space_after=Pt(4 if role=='section' else 3)
    for run in p.runs:
        run.font.name='Times New Roman'
        run.font.size=Pt(size)
        fonts=run._r.get_or_add_rPr().get_or_add_rFonts()
        for script in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+script),'Times New Roman')
        run.font.color.rgb=BLUE if role!='body' else RGBColor(0,0,0)
        if role!='body':run.bold=True;run.underline=True
    format_note(p)



def format_note(p):
    """Keep a note's wording; emphasize only its label, never the note text."""
    if p._p.xpath('.//w:drawing | .//w:pict | .//w:hyperlink | .//w:fldChar | .//w:fldSimple'):
        return
    match=re.match(r'^(\s*[*•]?\s*)(Notes?)(?=\b)(.*)$',p.text,re.I|re.S)
    if not match:return
    text=p.text
    for run in list(p.runs):p._p.remove(run._r)
    for value,label in [(match[1],False),(match[2],True),(match[3],False)]:
        if not value:continue
        run=p.add_run(value);run.font.name='Times New Roman';run.font.size=Pt(12)
        run.font.color.rgb=RGBColor(0,0,0);run.bold=label;run.underline=label
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.keep_together=True
    if not match[3].strip(' :.-'):p.paragraph_format.keep_with_next=True


def column_alignments(table,header_rows):
    result=[]
    for ci in range(len(table.columns)):
        headings=' '.join(table.cell(ri,ci).text for ri in sorted(header_rows))
        values=[table.cell(ri,ci).text.strip() for ri in range(len(table.rows)) if ri not in header_rows and table.cell(ri,ci).text.strip()]
        numeric=sum(numeric_text(value) or '₹' in value for value in values)
        centered=sum(all(p.alignment==WD_ALIGN_PARAGRAPH.CENTER for p in table.cell(ri,ci).paragraphs) for ri in range(len(table.rows)) if ri not in header_rows and table.cell(ri,ci).text.strip())
        semantic=bool(re.search(r'\b(?:quantity|qty|amount|rate|sr\.?\s*no\.?|serial|nos?|units?)\b',headings,re.I))
        result.append(WD_ALIGN_PARAGRAPH.CENTER if semantic or (values and (numeric>=len(values)/2 or centered==len(values))) else WD_ALIGN_PARAGRAPH.LEFT)
    return result

def numeric_text(text):
    return bool(re.fullmatch(r'[\s₹₹Rs.,/%+−–—<>≤≥()\d:-]+(?:\s*[A-Za-z³²°]+(?:/[A-Za-z]+)?)?',text.strip())) and bool(re.search(r'\d',text))


def remove_empty_cell_paragraphs(cell):
    """Discard imported blank lines while preserving images and valid cell XML."""
    paragraphs = cell.paragraphs
    meaningful = [p for p in paragraphs if p.text.strip() or p._p.xpath(
        './/w:drawing | .//w:pict | .//w:object | .//w:hyperlink | .//w:fldChar | .//w:fldSimple'
    )]
    # Word requires a paragraph at the end of every cell, including nested tables.
    last = cell._tc[-1]
    trailing = last if last.tag == qn('w:p') else None
    for p in paragraphs:
        if p in meaningful:
            continue
        if p._p is trailing and (cell.tables or not meaningful):
            continue
        cell._tc.remove(p._p)
    if cell._tc[-1].tag != qn('w:p'):
        cell.add_paragraph()


def format_table(table, width=None, header_rows=None, autofit=False, keep_body_bold=False):
    """keep_body_bold: the caller already decided body-cell emphasis (vendor item titles)."""
    try:table.style='Table Grid'
    except KeyError:pass  # Borders below still provide the same grid if the template omits this style.
    table.autofit=autofit
    table.alignment=WD_TABLE_ALIGNMENT.CENTER
    if header_rows is None:
        header_rows={i for i,row in enumerate(table.rows) if row._tr.xpath('./w:trPr/w:tblHeader')}

    alignments=column_alignments(table,header_rows)
    if width is not None:
        weights=[1]*len(table.columns)
        if autofit:
            for ci in range(len(table.columns)):
                lines=[line for row in table.rows for line in row.cells[ci].text.splitlines()]
                # Never narrower than the longest single word, so headers like "Quantity" do not split.
                longest_word=max((len(word) for line in lines for word in line.split()),default=0)+3
                weights[ci]=max(6,min(30,longest_word),min(60,max((len(line) for line in lines),default=6)))
        widths=[int(width*weight/sum(weights)) for weight in weights]
        for column,column_width in zip(table.columns,widths):column.width=column_width
        for row in table.rows:
            seen_cells=set()
            for ci,cell in enumerate(row.cells):
                if cell._tc in seen_cells:continue
                seen_cells.add(cell._tc)
                cell.width=sum(widths[ci:ci+int(cell._tc.grid_span)])
    borders=OxmlElement('w:tblBorders')
    for edge in ('top','left','bottom','right','insideH','insideV'):
        node=OxmlElement('w:'+edge)
        for key,value in [('val','single'),('sz','4'),('color',TABLE_BORDER_COLOR)]:node.set(qn('w:'+key),value)
        borders.append(node)
    props=table._tbl.tblPr
    for previous in list(props.findall(qn('w:tblBorders'))):props.remove(previous)
    props.append(borders)
    seen=set()
    for index,row in enumerate(table.rows):
        trpr=row._tr.get_or_add_trPr()
        for old in list(trpr.findall(qn('w:trHeight'))):trpr.remove(old)
        if trpr.find(qn('w:cantSplit')) is None:trpr.append(OxmlElement('w:cantSplit'))
        height=OxmlElement('w:trHeight');height.set(qn('w:val'),'437');height.set(qn('w:hRule'),'atLeast');trpr.append(height)
        for ci,cell in enumerate(row.cells):
            if cell._tc in seen:continue
            seen.add(cell._tc)
            remove_empty_cell_paragraphs(cell)
            cell.vertical_alignment=WD_ALIGN_VERTICAL.CENTER
            tcpr=cell._tc.get_or_add_tcPr()
            # Cell borders override table borders, including those imported from vendors.
            for old in list(tcpr.findall(qn('w:tcBorders'))):tcpr.remove(old)
            margins=tcpr.find(qn('w:tcMar'))
            if margins is None:margins=OxmlElement('w:tcMar');tcpr.append(margins)
            for edge,value in [('left','100'),('right','100'),('top','60'),('bottom','60')]:
                node=margins.find(qn('w:'+edge))
                if node is None:node=OxmlElement('w:'+edge);margins.append(node)
                node.set(qn('w:w'),value);node.set(qn('w:type'),'dxa')
            for old in list(tcpr.findall(qn('w:shd'))):tcpr.remove(old)
            if index in header_rows:
                shade=OxmlElement('w:shd')
                for key,value in [('val','clear'),('color','auto'),('fill',TABLE_HEADER_FILL)]:shade.set(qn('w:'+key),value)
                tcpr.append(shade)
            for pi,p in enumerate(cell.paragraphs):
                kept=[bool(r.bold) for r in p.runs]
                format_paragraph(p)
                p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER if index in header_rows else alignments[ci]
                p.paragraph_format.keep_with_next=pi<len(cell.paragraphs)-1
                for r,was_bold in zip(p.runs,kept):
                    r.bold=index in header_rows or (p.text.strip().startswith("₹") and numeric_text(p.text)) or (keep_body_bold and was_bold)
                format_note(p)
            for nested in cell.tables:format_table(nested,cell.width,autofit=autofit,keep_body_bold=keep_body_bold)
    keep_small_table_together(table)


def keep_small_table_together(table):
    """Keep short tables intact and long-table headers with their first data row."""
    import math
    estimated_height=0
    for row in table.rows:
        lines=[]
        for cell in row.cells:
            characters=max(8,int((cell.width or 914400)/914400*12))
            lines.append(sum(max(1,math.ceil(len(line)/characters)) for line in cell.text.splitlines()) or 1)
        estimated_height+=max(21.85,max(lines,default=1)*14+6)
    budget=450
    parent=getattr(table._parent,'_parent',None)
    if hasattr(parent,'sections'):
        section=parent.sections[0]
        budget=(section.page_height-section.top_margin-section.bottom_margin)/12700-36
    small=estimated_height<=budget
    # A heading's keep-with-next reaches only the next paragraph (the header).
    # Continue that chain through all leading header rows to the first data row.
    # Otherwise a long scope table can leave its heading/header on the prior page.
    leading_headers=0
    for row in table.rows:
        if not row._tr.xpath('./w:trPr/w:tblHeader'):break
        leading_headers+=1
    for ri,row in enumerate(table.rows):
        for cell in row.cells:
            for pi,p in enumerate(cell.paragraphs):
                p.paragraph_format.keep_together=True
                p.paragraph_format.keep_with_next=(
                    (small or ri<leading_headers) and ri<len(table.rows)-1
                ) or pi<len(cell.paragraphs)-1


def keep_content_sections_together(doc, nodes):
    """Start major scope/terms sections cleanly and keep headings attached."""
    from docx.text.paragraph import Paragraph
    for node in nodes:
        if node.tag!=qn('w:p'):continue
        p=Paragraph(node,doc._body)
        title=re.sub(r'[^a-z ]', '', p.text.casefold()).strip()
        title=' '.join(title.split())
        if title in {'scope of supply', 'scope of study', 'agreement terms'}:
            p.paragraph_format.page_break_before=True
            p.paragraph_format.keep_together=True
            p.paragraph_format.keep_with_next=True
        if p.text.strip() and any(run.font.size and run.font.size.pt>=14 for run in p.runs):
            p.paragraph_format.keep_together=True
            p.paragraph_format.keep_with_next=True
