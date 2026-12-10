"""Fast, escaped HTML view of the generated Plant DOCX, with an optional exact PDF view."""
import base64,io
import re
from html import escape
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table
from docx.oxml.ns import qn


def document_html(data):
    doc=Document(io.BytesIO(data));pages=[[]]
    def paragraph(p):
        parts=[]
        for item in p.iter_inner_content():
            for r in getattr(item,'runs',[item]):
                style=[]
                if r.bold:style.append('font-weight:bold')
                if r.italic:style.append('font-style:italic')
                if r.underline:style.append('text-decoration:underline')
                if r.font.size:style.append(f'font-size:{r.font.size.pt}pt')
                if r.font.color.rgb:style.append('color:#'+str(r.font.color.rgb))
                run_text=escape(r.text).replace('\n','<br>').replace('\t','&emsp;')
                # The cover's single right tab anchors the date to the margin.
                if '\tDate:' in r.text:
                    left,right=r.text.split('\t',1)
                    run_text='<span>'+escape(left)+'</span><span style="float:right">'+escape(right)+'</span>'
                if run_text:
                    parts.append('<span style="'+ ';'.join(style)+'">'+run_text+'</span>')
                for blip in r._r.xpath('.//a:blip'):
                    rid=blip.get(qn('r:embed'));asset=p.part.related_parts.get(rid)
                    if asset:
                        blob=asset.blob;content_type=asset.content_type
                        crop=blip.getparent().find(qn('a:srcRect'))
                        if crop is not None and any(int(v) for v in crop.attrib.values()):
                            from PIL import Image
                            try:
                                with Image.open(io.BytesIO(blob)) as image:
                                    width,height=image.size
                                    box=(round(width*int(crop.get('l',0))/100000),round(height*int(crop.get('t',0))/100000),round(width*(1-int(crop.get('r',0))/100000)),round(height*(1-int(crop.get('b',0))/100000)))
                                    if box[2]>box[0] and box[3]>box[1]:
                                        output=io.BytesIO();image.crop(box).save(output,format='PNG');blob=output.getvalue();content_type='image/png'
                            except (OSError,ValueError):pass
                        extent=blip.xpath('ancestor::w:drawing//wp:extent')
                        dimensions=''
                        if extent:
                            dimensions=f'width:{int(extent[0].get("cx"))/12700:g}pt;'
                        parts.append('<img style="max-width:100%;height:auto;'+dimensions+'" src="data:'+content_type+';base64,'+base64.b64encode(blob).decode()+'">')
        alignment={0:'left',1:'center',2:'right',3:'justify'}.get(p.alignment,'left')
        fmt=p.paragraph_format
        style='text-align:'+alignment+';'
        if fmt.space_before is not None:style+=f'margin-top:{fmt.space_before.pt}pt;'
        if fmt.space_after is not None:style+=f'margin-bottom:{fmt.space_after.pt}pt;'
        if fmt.line_spacing is not None:
            style+='line-height:'+ (f'{fmt.line_spacing.pt}pt' if hasattr(fmt.line_spacing,'pt') else str(fmt.line_spacing))+';'
        if fmt.keep_together:style+='break-inside:avoid;'
        if fmt.left_indent is not None:style+=f'padding-left:{fmt.left_indent.pt}pt;'
        if fmt.first_line_indent is not None:style+=f'text-indent:{fmt.first_line_indent.pt}pt;'
        return '<p style="'+style+'">'+(''.join(parts) or '&nbsp;')+'</p>'
    def table(t):
        result=[]
        border=t._tbl.xpath('./w:tblPr/w:tblBorders/w:insideH/@w:color')
        border_style=f'border-color:#{border[0]};' if border and re.fullmatch(r'[0-9A-Fa-f]{6}',border[0]) else ''
        for row in t.rows:
            cells=[]
            height_style=f'height:{row.height.pt:g}pt;' if row.height else ''
            grid_column=int(row._tr.xpath('./w:trPr/w:gridBefore/@w:val')[0]) if row._tr.xpath('./w:trPr/w:gridBefore/@w:val') else 0
            for cell in row._tr.tc_lst:
                column=grid_column
                grid_column+=int(cell.grid_span)
                merge=cell.xpath('./w:tcPr/w:vMerge')
                if merge and merge[0].get(qn('w:val'))!='restart':continue
                from docx.table import _Cell
                c=_Cell(cell,t);span=cell.xpath('./w:tcPr/w:gridSpan/@w:val');rs=1
                if merge:
                    remaining=False
                    for following in t.rows:
                        if following._tr is row._tr:remaining=True;continue
                        if not remaining:continue
                        offset=int(following._tr.xpath('./w:trPr/w:gridBefore/@w:val')[0]) if following._tr.xpath('./w:trPr/w:gridBefore/@w:val') else 0
                        matching=None
                        for candidate in following._tr.tc_lst:
                            if offset==column:
                                matching=candidate
                                break
                            offset+=int(candidate.grid_span)
                        if matching is None or matching.grid_span!=cell.grid_span:break
                        m=matching.xpath('./w:tcPr/w:vMerge')
                        if not m or m[0].get(qn('w:val'))=='restart':break
                        rs+=1
                shade=cell.xpath('./w:tcPr/w:shd/@w:fill')
                background='background:#'+shade[0]+';' if shade and shade[0] not in {'auto','none'} else ''
                contents=[]
                for child in cell:
                    if child.tag==qn('w:p'):contents.append(paragraph(Paragraph(child,c)))
                    elif child.tag==qn('w:tbl'):contents.append(table(Table(child,c)))
                cells.append(f'<td style="{background}{border_style}{height_style}" colspan="{int(span[0]) if span else 1}" rowspan="{rs}">'+''.join(contents)+'</td>')
            result.append('<tr>'+''.join(cells)+'</tr>')
        widths=[column.width or 1 for column in t.columns]
        columns='<colgroup>'+''.join(f'<col style="width:{width/sum(widths)*100:.2f}%">' for width in widths)+'</colgroup>'
        return '<table style="table-layout:'+('auto' if t.autofit else 'fixed')+'">'+columns+''.join(result)+'</table>'
    for child in doc.element.body:
        if child.tag==qn('w:p'):
            p=Paragraph(child,doc._body)
            if p.paragraph_format.page_break_before and pages[-1]:pages.append([])
            pages[-1].append(paragraph(p))
        elif child.tag==qn('w:tbl'):pages[-1].append(table(Table(child,doc._body)))
    header=''.join(paragraph(p) for p in doc.sections[0].header.paragraphs)
    footer=''.join(paragraph(p) for p in doc.sections[0].footer.paragraphs)
    return '''<style>body{margin:0;background:#dce4e9}.paper{background:white;margin:12px auto;padding:28px 32px;min-height:650px;font:12pt "Times New Roman",serif;color:black;box-shadow:0 2px 8px #9aa7b3}.paper p{margin:0 0 7px;white-space:normal;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;table-layout:fixed;margin:8px 0}td{border:1px solid #777;padding:3pt 5pt;vertical-align:middle;overflow-wrap:anywhere}.paper td p{margin:0}.header,.footer{font-size:9pt}.footer{margin-top:25px}</style>'''+''.join('<div class="paper"><div class="header">'+header+'</div>'+''.join(p)+'<div class="footer">'+footer+'</div></div>' for p in pages)
