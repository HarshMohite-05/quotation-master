"""Reference-specific Commercial content, inserted into the shared city letterhead."""
from pathlib import Path
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from documents.pagination import set_repeat_table_header, set_table_row_cant_split, set_cell_margins, set_cell_background
from services.calculations import format_inr

BLUE = RGBColor.from_string('215E99')


def paragraph(doc, text='', *, bold=False, before=0, after=0, keep=False):
    p=doc.add_paragraph()
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing=1
    p.paragraph_format.space_before=Pt(before); p.paragraph_format.space_after=Pt(after)
    p.paragraph_format.keep_with_next=keep
    r=p.add_run(text); r.font.name='Times New Roman'; r.font.size=Pt(12); r.bold=bold
    return p


def table(doc, headers, values, proportions, descriptive):
    t=doc.add_table(rows=1, cols=len(headers)); t.autofit=False
    borders=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        border=OxmlElement('w:'+edge)
        for key,value in [('val','single'),('sz','6'),('color','000000')]: border.set(qn('w:'+key),value)
        borders.append(border)
    t._tbl.tblPr.append(borders)
    t.alignment=WD_TABLE_ALIGNMENT.LEFT
    section=doc.sections[-1]
    available=section.page_width-section.left_margin-section.right_margin
    for col, fraction in zip(t.columns, proportions): col.width=int(available*fraction)
    t._tbl.tblPr.find(qn("w:tblW")).set(qn("w:w"),str(int(available/635)))
    t._tbl.tblPr.find(qn("w:tblW")).set(qn("w:type"),"dxa")
    set_repeat_table_header(t.rows[0])
    for i, entries in enumerate([headers]+values):
        row=t.rows[0] if i==0 else t.add_row()
        # Very long rows may split naturally; ordinary rows stay together.
        if sum(len(str(v)) for v in entries) < 1800: set_table_row_cant_split(row)
        for j,(cell,value) in enumerate(zip(row.cells, entries)):
            cell.width=t.columns[j].width
            set_cell_margins(cell,top=80,bottom=80,left=100,right=100)
            p=cell.paragraphs[0]; p.paragraph_format.line_spacing=1
            p.paragraph_format.space_after=Pt(0)
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER if i==0 or j not in descriptive else WD_ALIGN_PARAGRAPH.LEFT
            r=p.add_run(str(value)); r.font.name='Times New Roman'; r.font.size=Pt(12)
            r.bold=i==0 or (len(headers)==2 and j==0)
            if i==0: set_cell_background(cell,'D9D9D9')
    return t


def render_commercial(doc, context):
    metadata=doc.add_table(rows=1,cols=2)
    metadata.autofit=False
    width=doc.sections[-1].page_width-doc.sections[-1].left_margin-doc.sections[-1].right_margin
    metadata._tbl.tblPr.find(qn("w:tblW")).set(qn("w:w"),str(int(width/635)))
    metadata._tbl.tblPr.find(qn("w:tblW")).set(qn("w:type"),"dxa")
    for index, value in enumerate([context.quotation_number, 'Date: '+context.quotation_date]):
        metadata.columns[index].width=int(width*.5)
        cell=metadata.cell(0,index); cell.width=int(width*.5)
        p=cell.paragraphs[0]; p.paragraph_format.keep_with_next=True
        p.paragraph_format.space_after=Pt(14);p.paragraph_format.line_spacing=1
        p.alignment=WD_ALIGN_PARAGRAPH.LEFT if index==0 else WD_ALIGN_PARAGRAPH.RIGHT
        r=p.add_run(value);r.bold=True;r.font.name='Times New Roman';r.font.size=Pt(12)
    borders=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        element=OxmlElement('w:'+edge);element.set(qn('w:val'),'nil');borders.append(element)
    metadata._tbl.tblPr.append(borders)
    set_table_row_cant_split(metadata.rows[0])
    customer=context.customer
    from services.commercial import customer_address
    address=customer_address(customer)
    for text in ['To,',customer.get('company_name',''),address,'Site: '+str(customer.get('site_location') or '')]:
        paragraph(doc,text,bold=True,keep=True)
    paragraph(doc,'Kind Attn: '+str(customer.get('contact_person') or ''),bold=True,before=10,after=14,keep=True)
    p=paragraph(doc,'Subject: '+context.subject,bold=True,after=12,keep=True)
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs: r.font.size=Pt(14); r.underline=True; r.font.color.rgb=BLUE
    paragraph(doc,'Dear Sir,',after=10,keep=True)
    item=context.pricing_items[0]
    table(doc,['Sr. No.','Description','Amount'],[[1,item['item_name'],format_inr(item['rate'])]],[.10,.65,.25],{1})
    p=paragraph(doc,'Commercial Terms',bold=True,before=24,after=8,keep=True)
    for r in p.runs: r.font.size=Pt(16); r.underline=True; r.font.color.rgb=BLUE
    terms=context.commercial_terms
    table(doc,['Terms','Details'],[[t['title'],t['text']] for t in terms],[.32,.68],{0,1})
    # Keep sign-off together, including the proportional seal/signature image.
    paragraph(doc,'For,',before=14,keep=True)
    paragraph(doc,'Nirmaan WaterTech Solutions Pvt. Ltd.',bold=True,keep=True)
    p=paragraph(doc,keep=True)
    for path in [context.seal_path,context.signatory.get('file_path')]:
        if path and Path(path).is_file(): p.add_run().add_picture(path,width=Inches(1.05))
    paragraph(doc,str(context.signatory.get('name') or ''),bold=True,keep=True)
    paragraph(doc,str(context.signatory.get('email') or ''))
    # Style the extra metadata run too.
    for p in doc.paragraphs:
        for r in p.runs:
            if r.font.name is None: r.font.name='Times New Roman'; r.font.size=Pt(12)
