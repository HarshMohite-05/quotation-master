"""Render explicitly selected vendor blocks without rebuilding predefined technical fields."""
from pathlib import Path
import re
from docx.shared import Pt, Inches, Cm
from docx.oxml.ns import qn

# Marker sits 0.65 cm in from the margin; text and wrapped lines start at 1.25 cm.
LIST_TEXT_INDENT=Cm(1.25)
LIST_HANGING=Cm(0.6)
PLACEHOLDER=re.compile(r'\s*[-–—_]{2,}\s*')


def _lines(cell):
    return [line for line in cell.get('text','').splitlines() if line.strip()]


def _starts_bold(cell):
    runs=[run for p in cell.get('paragraphs',[]) for run in p.get('runs',[]) if run.get('text','').strip()]
    return bool(runs) and bool(runs[0].get('bold'))


def title_columns(rows,header_rows):
    """Columns whose multi-line cells are 'item title + details', judged from vendor bold.

    Vendors bold titles inconsistently (whole cell, title only, or nothing), so a column
    qualifies when most of its multi-line cells start in bold; every item in it is then
    shown the same way: title line bold, details plain.
    """
    found=set();counts={}
    for ri,row in enumerate(rows):
        if ri in header_rows:continue
        for cell in row['cells']:
            if cell.get('vmerge')=='continue' or len(_lines(cell))<2:continue
            total,bold=counts.get(cell['column'],(0,0))
            counts[cell['column']]=(total+1,bold+_starts_bold(cell))
    for column,(total,bold) in counts.items():
        if bold>=2 and bold*2>=total:found.add(column)
    return found


def emphasise_title(cell):
    """Paragraph data for a title-column cell: first line bold, the rest plain."""
    paragraphs=cell.get('paragraphs') or [{'text':cell.get('text',''),'runs':[{'text':cell.get('text','')}]}]
    if len(_lines(cell))<2:
        # A single-line item is all title; keep the vendor's emphasis for it.
        bold=_starts_bold(cell)
        return [dict(p,runs=[dict(r,bold=bold) for r in p.get('runs') or [{'text':p.get('text','')}]]) for p in paragraphs]
    result=[];in_title=True;seen=False
    for p in paragraphs:
        runs=[]
        for run in p.get('runs') or [{'text':p.get('text','')}]:
            text=run.get('text','')
            if not in_title:
                runs.append(dict(run,bold=False));continue
            # Leading line breaks before any title text do not end the title.
            lead=len(text)-len(text.lstrip('\n')) if not seen else 0
            cut=text.find('\n',lead)
            if cut<0:
                runs.append(dict(run,bold=True));seen=seen or bool(text.strip())
                continue
            if text[:cut].strip() or seen:
                runs.append(dict(run,text=text[:cut],bold=True))
                runs.append(dict(run,text=text[cut:],bold=False))
                in_title=False
            else:
                runs.append(dict(run,bold=True))
        result.append(dict(p,runs=runs))
        if seen or any(r.get('text','').strip() for r in runs):in_title=False
    return result


def _implied_lists(blocks):
    """Treat short plain lines after a lead-in ending with ':' as bullet points.

    Vendors often type advantages as separate plain paragraphs under a line such as
    '... for various reasons like:'. At least two such lines are required.
    """
    result=list(blocks);i=0
    def plain(b):
        return b.get('kind')=='paragraph' and not (b.get('editor_format') or {}).get('list')
    while i<len(result):
        b=result[i]
        if plain(b) and b.get('text','').rstrip().endswith(':'):
            j=i+1
            while (j<len(result) and plain(result[j]) and '\n' not in result[j].get('text','').strip()
                   and 0<len(result[j].get('text','').strip())<=160 and not result[j]['text'].rstrip().endswith(':')):
                j+=1
            if j-i-1>=2:
                for k in range(i+1,j):result[k]=dict(result[k],kind='list')
            i=j
        else:i+=1
    return result


def _paragraph(doc, block, paragraph=None):
    styles=block.get('editor_format',{})
    if (block.get('kind')=='list' or styles.get('list') in {'Bullets','Numbered'}) and '\n' in block.get('text','') and paragraph is None:
        result=None
        lines=[line for line in block['text'].splitlines() if line.strip()]
        for index,line in enumerate(lines,1):
            item=dict(block,text=line,runs=[{'text':line}],editor_list_index=block.get('editor_list_index',1)+index-1)
            result=_paragraph(doc,item)
            result.paragraph_format.keep_with_next=len(lines)<=12 and index<len(lines)
            result.paragraph_format.space_after=Pt(3 if index<len(lines) else 8)
        return result
    if styles.get('list') in {'Bullets','Numbered'}:
        plain=re.sub(r'^\s*(?:[•●▪]\s*|-\s+|\d+[.)]\s+)', '', block.get('text',''))
        block=dict(block,text=plain,runs=[{'text':plain}])
    p = paragraph if paragraph is not None else doc.add_paragraph()
    for run in block.get('runs') or [{'text':block.get('text','')}]:
        r=p.add_run(run.get('text',''))
        r.bold=run.get('bold',block.get('kind')=='heading')
        r.italic=run.get('italic',False);r.underline=run.get('underline',False)
        r.font.name='Times New Roman'
        r.font.size=Pt(12)
    if block.get('kind')=='list' and not block.get('text','').lstrip().startswith(('•','-')):
        # Explicit bullet avoids importing vendor numbering IDs into the template.
        from docx.oxml import OxmlElement
        # A tab (not a space) after the marker aligns the first line with the
        # hanging indent, so wrapped lines start under the text, not the marker.
        r=OxmlElement('w:r');t=OxmlElement('w:t');t.text=(str(block.get('editor_list_index',1))+'.' if styles.get('list')=='Numbered' else '•');t.set(qn('xml:space'),'preserve');r.append(t);r.append(OxmlElement('w:tab'))
        p._p.insert(1 if p._p.pPr is not None else 0,r)
    p.paragraph_format.space_after=Pt(8)
    from documents.pe_formatting import format_paragraph
    role=("section" if block.get("level",2)<=2 else "subheading") if block.get("kind")=="heading" else "body"
    format_paragraph(p,role)
    p.paragraph_format.widow_control=True
    if role in {'section','subheading'}:
        p.paragraph_format.space_before=Pt(10)
        p.paragraph_format.space_after=Pt(6)
    if block.get('kind')=='list' and paragraph is None:
        p.paragraph_format.left_indent=LIST_TEXT_INDENT
        p.paragraph_format.first_line_indent=-LIST_HANGING
        p.paragraph_format.tab_stops.add_tab_stop(LIST_TEXT_INDENT)
    if role=="body" and not block.get('_keep_bold'):
        for run in p.runs:run.bold=False
    if styles:
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        p.alignment={'Left':WD_ALIGN_PARAGRAPH.LEFT,'Centre':WD_ALIGN_PARAGRAPH.CENTER,'Right':WD_ALIGN_PARAGRAPH.RIGHT}.get(styles.get('alignment'),WD_ALIGN_PARAGRAPH.LEFT)
        for run in p.runs:
            run.bold=styles.get('bold',False);run.italic=styles.get('italic',False);run.underline=styles.get('underline',False)
    if role in {'section', 'subheading'}:
        # Heading typography must survive saved editor emphasis settings.
        from documents.pe_formatting import BLUE
        for run in p.runs:
            run.font.color.rgb = BLUE
            run.bold = True
            run.underline = True
    from documents.pe_formatting import format_note
    format_note(p)
    return p


def render_selected(doc, document):
    start_nodes=list(doc.element.body) if hasattr(doc,'element') else None
    point_group=[]
    numbered_index=1
    def finish_points():
        import math
        short=sum(max(1,math.ceil(len(p.text)/75)) for p in point_group)<=30
        if short:
            for index,p in enumerate(point_group):
                p.paragraph_format.keep_with_next=index<len(point_group)-1
                p.paragraph_format.space_after=Pt(3 if index<len(point_group)-1 else 8)
        point_group.clear()
    for block in _implied_lists(document.get('picked_blocks',[])):
        if block['kind']!='list':
            finish_points()
            numbered_index=1
        if block['kind']=='table':
            rows=block.get('rows',[])
            if not rows or not block.get('column_count'):continue
            table=doc.add_table(rows=len(rows),cols=block['column_count'])
            # format_table below handles templates without the built-in grid
            # style and applies explicit borders in either case.
            from docx.oxml import OxmlElement
            from services.pe_table_headers import header_rows as detect_headers
            header_rows = detect_headers(block)
            for index in header_rows:
                table.rows[index]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
            titles=title_columns(rows,header_rows)
            for ri,row in enumerate(rows):
                for cell in row['cells']:
                    if cell.get('vmerge')=='continue':continue
                    ci=cell['column'];rs=cell.get('rowspan',1);cs=cell.get('colspan',1)
                    target=table.cell(ri,ci)
                    if rs>1 or cs>1:target=target.merge(table.cell(ri+rs-1,ci+cs-1))
                    target.text=''
                    titled=ci in titles and ri not in header_rows
                    for index,pdata in enumerate(emphasise_title(cell) if titled else (cell.get('paragraphs') or [{'text':cell.get('text','')}])):
                        # Body bold is decided here (item titles only); format_table keeps it.
                        pdata=dict(pdata,_keep_bold=titled)
                        if PLACEHOLDER.fullmatch(pdata.get('text','')):
                            # Vendor "-----" fillers mean "not applicable"; show one clean dash.
                            pdata=dict(pdata,text='–',runs=[{'text':'–'}])
                        _paragraph(doc,pdata,target.paragraphs[0] if index==0 else target.add_paragraph())
                    for nested in cell.get('tables',[]):
                        render_selected(target,{'picked_blocks':[dict(nested,kind='table')]})
            from documents.pe_formatting import format_table
            section=doc.sections[0] if hasattr(doc,'sections') else None
            format_table(table,section.page_width-section.left_margin-section.right_margin if section else None,header_rows=header_rows,autofit=True,keep_body_bold=True)
            # The document-wide final table pass must keep vendor item-title emphasis too.
            if hasattr(doc,'sections'):
                if not hasattr(doc,'_pe_vendor_tables'):doc._pe_vendor_tables=[]
                doc._pe_vendor_tables.append(table._tbl)
            # A real paragraph after a table creates spacing without an extra row.
            gap=doc.add_paragraph()
            gap.paragraph_format.space_before=Pt(0)
            gap.paragraph_format.space_after=Pt(0)
            gap.paragraph_format.line_spacing=Pt(8)
            gap.add_run().font.size=Pt(1)
        elif block['kind']=='image':
            asset=document.get('assets',{}).get(block.get('asset_id'),{})
            path=asset.get('path')
            if path and Path(path).is_file():
                from PIL import Image
                with Image.open(path) as image:w,h=image.size
                scale=min(6/w,7/h)
                doc.add_paragraph().add_run().add_picture(path,width=Inches(w*scale),height=Inches(h*scale))
        elif block['kind']!='spacer':
            start=len(doc.paragraphs)
            numbered=block.get('editor_format',{}).get('list')=='Numbered'
            _paragraph(doc,dict(block,editor_list_index=numbered_index) if numbered else block)
            if numbered:numbered_index+=max(1,len([line for line in block.get('text','').splitlines() if line.strip()]))
            elif block['kind']=='list':numbered_index=1
            if block['kind']=='list':point_group.extend(doc.paragraphs[start:])
    finish_points()
    if start_nodes is not None:
        from documents.pe_formatting import keep_content_sections_together
        keep_content_sections_together(doc,[node for node in doc.element.body if node not in start_nodes and node.tag!=qn('w:sectPr')])
