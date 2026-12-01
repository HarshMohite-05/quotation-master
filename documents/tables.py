"""Deterministic bordered tables following the quotation SOP."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from documents.pagination import set_cell_margins, set_repeat_table_header, set_table_row_cant_split
from services.calculations import format_inr


def apply_table_grid(table):
    """Use the template's grid style, with explicit borders when it is absent."""
    try:
        table.style = 'Table Grid'
    except KeyError:
        properties = table._tbl.tblPr
        borders = properties.find(qn('w:tblBorders'))
        if borders is None:
            borders = OxmlElement('w:tblBorders')
            properties.append(borders)
        for edge in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
            border = borders.find(qn('w:' + edge))
            if border is None:
                border = OxmlElement('w:' + edge)
                borders.append(border)
            for key, value in [('val', 'single'), ('sz', '6'), ('color', '000000')]:
                border.set(qn('w:' + key), value)


def _table(doc, headers, rows, descriptive):
    table = doc.add_table(rows=1, cols=len(headers))
    apply_table_grid(table)
    table.autofit = False
    width = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
    if len(headers) == 3: proportions = [.08, .76, .16]
    else: proportions = [.06, .44, .09, .09, .16, .16]
    for column, proportion in zip(table.columns, proportions): column.width = int(width * proportion)
    set_repeat_table_header(table.rows[0])
    for row_index, values in enumerate([headers] + rows):
        row = table.rows[0] if row_index == 0 else table.add_row()
        set_table_row_cant_split(row)
        for index, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = table.columns[index].width
            set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if row_index == 0 or index not in descriptive else WD_ALIGN_PARAGRAPH.LEFT
            run = paragraph.add_run(str(value))
            run.font.name = 'Times New Roman'; run.font.size = Pt(12); run.bold = row_index == 0
    return table


def build_equipment_table(doc, equipment):
    rows=[]
    for i,item in enumerate(equipment,1):
        spec='\n'.join(str(item[k]) for k in ['item_name','description'] if item.get(k))
        if item.get('make'): spec += '\nMake: ' + str(item['make'])
        if item.get('model'): spec += '\nModel: ' + str(item['model'])
        rows.append([str(i),spec,str(item.get('quantity','')) + ' ' + str(item.get('unit',''))])
    if rows: _table(doc,['Sr. No.','Equipment Technical Specifications','Quantity'],rows,{1})


def build_pricing_table(doc, pricing_items, financials):
    rows=[]
    for i,item in enumerate(financials.get('items',pricing_items),1):
        description='\n'.join(str(item[k]) for k in ['item_name','description'] if item.get(k))
        rows.append([i, description, item.get('quantity',1), item.get('unit',''),
                     format_inr(item.get('rate',0)), format_inr(item.get('taxable_amount',item.get('amount',0)))])
    _table(doc,['Sr. No.','Description / Specification','Quantity','Unit','Unit Rate','Amount'],rows,{1})
    for label,key in [('Subtotal','subtotal'),('Discount','overall_discount'),('Tax calculated','tax_amount'),('Additional charges','additional_charges'),('Total','grand_total')]:
        if key in {'subtotal','grand_total'} or financials.get(key): doc.add_paragraph(f'{label}: {format_inr(financials.get(key,0))}')
    if not financials.get('tax_amount'): doc.add_paragraph('Tax is stated separately in selected commercial terms; no GST is included in the total.')
    doc.add_paragraph(financials.get('grand_total_in_words',''))
