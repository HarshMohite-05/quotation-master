"""Final client-ready layout applied to a rendering copy after final review."""
import re
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from services.quotation_polish import normalise_text

LABELS=r'(?:Make|Type|Material|MOC|Flow|Head|Capacity|Size|Includes|Model|Motor Make|Spacing|Length|Operation|Media|Speed|Housing|Wiring|Valves|Header|Accessories|Remarks)'


def polish_document(doc):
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
    for p in doc.paragraphs:
        style_name=p.style.name if p.style is not None else ''
        heading=(p.text.startswith('Subject:') or style_name in {'Title','Subtitle'}
                 or style_name.startswith('Heading')
                 or any(r.font.size and r.font.size.pt>=14 for r in p.runs))
        paragraph(p,heading)
    def table(t, available=None):
        headers=' '.join(c.text for c in t.rows[0].cells).casefold() if t.rows else ''
        equipment=('equipment' in headers and ('specification' in headers or 'technical' in headers))
        work='civil work' in headers or 'work description' in headers
        if len(t.columns)==3 and (equipment or work):
            titles=['Sr. No.','Equipment Specification','Quantity'] if equipment else ['No.','Work Description','Quantity']
            for c,title in zip(t.rows[0].cells,titles):c.text=title
            available=available or (doc.sections[0].page_width-doc.sections[0].left_margin-doc.sections[0].right_margin)
            for col,weight in zip(t.columns,[.09,.76,.15]):col.width=int(available*weight)
            for row in t.rows:
                for ci,c in enumerate(row.cells):c.width=t.columns[ci].width
        props=t._tbl.tblPr
        borders=props.find(qn('w:tblBorders'))
        if borders is not None:
            for edge in borders:edge.set(qn('w:color'),'D9D9D9');edge.set(qn('w:sz'),'4')
        seen=set()
        for ri,row in enumerate(t.rows):
            header=bool(row._tr.xpath('./w:trPr/w:tblHeader'))
            for ci,c in enumerate(row.cells):
                if c._tc in seen:continue
                seen.add(c._tc)
                if ri>0 and (equipment or work) and ci==1 and not c._tc.xpath('.//w:tbl | .//w:drawing | .//w:pict | .//w:hyperlink | .//w:fldChar | .//w:fldSimple'):
                    # Existing equipment name is the first source line. Split only
                    # explicit specification labels; never invent a name or field.
                    text=normalise_text(c.text)
                    text=re.sub(r'(?<!\n)\s*(?=\b'+LABELS+r'\s*:)', '\n',text).strip()
                    lines=[line for line in text.splitlines() if line.strip()]
                    c.text=''
                    for i,line in enumerate(lines):
                        p=c.paragraphs[0] if i==0 else c.add_paragraph()
                        p.clear()
                        run=p.add_run(line)
                        run.bold=i==0 and not re.match(r'^'+LABELS+r'\s*:',line,re.I)
                if ri>0 and (equipment or work) and ci==2 and not c.text.strip():c.text='—'
                from documents.pe_formatting import remove_empty_cell_paragraphs
                remove_empty_cell_paragraphs(c)
                c.vertical_alignment=WD_ALIGN_VERTICAL.CENTER
                for p in c.paragraphs:
                    paragraph(p)
                    for r in p.runs:
                        r.font.name='Times New Roman'
                        fonts=r._r.get_or_add_rPr().get_or_add_rFonts()
                        for key in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+key),'Times New Roman')
                        r.font.size=Pt(12)
                    p.paragraph_format.space_before=Pt(0)
                    p.paragraph_format.space_after=Pt(0)
                    p.paragraph_format.line_spacing=1
                    if equipment or work:p.alignment=WD_ALIGN_PARAGRAPH.LEFT if ci==1 and not header else WD_ALIGN_PARAGRAPH.CENTER
                    for r in p.runs:
                        if header:r.bold=True
                        elif re.match(r'^'+LABELS+r'\s*:',p.text,re.I):r.bold=False
                for nested in c.tables:table(nested,c.width)
        from documents.pe_formatting import keep_small_table_together
        keep_small_table_together(t)
    for t in doc.tables:table(t)
    return doc
