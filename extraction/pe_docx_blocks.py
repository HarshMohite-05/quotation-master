"""Ordered, lossless-text Word blocks for the Plant vendor picker."""
from __future__ import annotations
import io
import hashlib
from docx import Document
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph
from docx.oxml.ns import qn


def _effective(run, name, paragraph):
    value = getattr(run, name)
    if value is not None:
        return value
    style = paragraph.style
    while style is not None:
        value = getattr(style.font, name)
        if value is not None:
            return value
        style = style.base_style
    return None


def paragraph_data(paragraph):
    runs=[]
    # iter_inner_content retains hyperlinks instead of dropping their display text.
    for item in paragraph.iter_inner_content():
        for run in getattr(item, 'runs', [item]):
            runs.append({'text':run.text,'bold':bool(_effective(run,'bold',paragraph)),
                         'underline':bool(_effective(run,'underline',paragraph)),
                         'italic':bool(_effective(run,'italic',paragraph)),
                         'font':run.font.name,'size_pt':run.font.size.pt if run.font.size else None})
    num = paragraph._p.xpath('./w:pPr/w:numPr')
    style=paragraph.style
    style_name=style.name if style else ''
    style_id=style.style_id if style else ''
    if not num and style is not None:
        num=style.element.xpath('./w:pPr/w:numPr')
    numbering=None
    if num:
        ids=num[0].xpath('./w:numId/@w:val')
        levels=num[0].xpath('./w:ilvl/@w:val')
        numbering={'num_id':ids[0] if ids else None,'level':int(levels[0]) if levels else 0}
    return {'text':paragraph.text, 'runs':runs, 'style':style_name, 'style_id':style_id,
            'alignment':str(paragraph.alignment), 'numbering':numbering,
            'page_break_before':bool(paragraph.paragraph_format.page_break_before),
            'contains_page_break':bool(paragraph._p.xpath('.//w:br[@w:type="page"]'))}


def table_data(table):
    """Store physical cells plus a logical grid; horizontal/vertical spans are explicit."""
    rows=[];grid=[];active={};width=len(table.columns)
    for ri,row in enumerate(table.rows):
        cells=[];logical=[None]*width
        before=row._tr.xpath('./w:trPr/w:gridBefore/@w:val')
        ci=int(before[0]) if before else 0
        for tc in row._tr.tc_lst:
            span_values=tc.xpath('./w:tcPr/w:gridSpan/@w:val')
            span=int(span_values[0]) if span_values else 1
            merge=tc.xpath('./w:tcPr/w:vMerge')
            merge_state=(merge[0].get(qn('w:val')) or 'continue') if merge else None
            cell=_Cell(tc,table)
            paragraphs=[paragraph_data(p) for p in cell.paragraphs]
            content=cell.text
            cell_data={'row':ri,'column':ci,'colspan':span,'rowspan':1,'text':content,
                       'paragraphs':paragraphs,'vmerge':merge_state,
                       'tables':[table_data(t) for t in cell.tables]}
            if merge_state=='continue' and ci in active:
                origin=active[ci];origin['rowspan']+=1
                for col in range(ci,min(ci+span,width)):
                    logical[col]={'origin_row':origin['row'],'origin_column':origin['column'],'merged':True}
            else:
                for col in range(ci,min(ci+span,width)):
                    logical[col]={'origin_row':ri,'origin_column':ci,'merged':col!=ci}
                    if merge_state=='restart':active[col]=cell_data
                    else:active.pop(col,None)
            cells.append(cell_data);ci+=span
        rows.append({'cells':cells,'repeat_header':bool(row._tr.xpath('./w:trPr/w:tblHeader'))})
        grid.append(logical)
    # Table.text does not exist: construct complete text from physical origins only.
    text='\n'.join('\t'.join(c['text'] for c in row['cells'] if c['vmerge']!='continue') for row in rows)
    return {'rows':rows,'grid':grid,'column_count':width,'text':text,
            'style':table.style.name if table.style else None}


def read_docx_blocks(file_bytes):
    document=Document(io.BytesIO(file_bytes));blocks=[];assets={}
    def image_blocks(element, location, region):
        found=[]
        for rid in element.xpath('.//a:blip/@r:embed | .//*[local-name()="imagedata"]/@*[local-name()="id"]'):
            part=location.part.related_parts.get(rid)
            if part is None:continue
            digest=hashlib.sha256(part.blob).hexdigest()
            assets[digest]={'bytes':part.blob,'content_type':part.content_type}
            found.append({'kind':'image','text':'','asset_id':digest,'content_type':part.content_type,'region':region})
        return found
    def walk(container, parent, region):
        for index,child in enumerate(container):
            locator=f'{region}/{index}'
            if child.tag==qn('w:p'):
                p=Paragraph(child,parent);data=paragraph_data(p)
                # Empty paragraphs are retained as explicit spacers, including page breaks.
                if p.text.strip() or data['contains_page_break'] or data['page_break_before']:
                    blocks.append({'kind':'paragraph' if p.text else 'spacer', **data,'region':region,'locator':locator,'raw_ooxml':child.xml})
                for textbox_index, textbox in enumerate(child.xpath('.//w:txbxContent/w:p')):
                    contents=paragraph_data(Paragraph(textbox,parent))
                    if contents['text'].strip():
                        blocks.append({'kind':'paragraph',**contents,'region':region,'locator':locator+f'/textbox-{textbox_index}','raw_ooxml':textbox.xml})
                for image in image_blocks(child,parent,region):
                    blocks.append({**image,'locator':locator+'/image'})
            elif child.tag==qn('w:tbl'):
                table=Table(child,parent)
                blocks.append({'kind':'table',**table_data(table),'region':region,'locator':locator,'raw_ooxml':child.xml})
                # Cell images are assets on the table, not extra blocks duplicated after it.
                images=image_blocks(child,parent,region)
                if images:blocks[-1]['images']=images
    seen=set()
    for section in document.sections:
        for name in ['header','first_page_header','even_page_header']:
            story=getattr(section,name)
            if story.part.partname in seen:continue
            seen.add(story.part.partname);walk(story._element,story,'header')
    walk(document.element.body,document._body,'body')
    for section in document.sections:
        for name in ['footer','first_page_footer','even_page_footer']:
            story=getattr(section,name)
            if story.part.partname in seen:continue
            seen.add(story.part.partname);walk(story._element,story,'footer')
    for index,block in enumerate(blocks):
        block['id']='b-'+hashlib.sha256(f'{index}:{block.get("locator")}:{block.get("text")}'.encode()).hexdigest()[:16]
        block['order']=index
    return {'blocks':blocks,'assets':assets,'section_count':len(document.sections)}
