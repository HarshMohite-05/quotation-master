"""Plant-only editable blocks and validated ordering."""
from uuid import uuid4


def new_block(kind, rows=3, columns=3):
    block={'id':'custom_'+uuid4().hex,'kind':kind,'text':'','runs':[],'custom':True}
    if kind=='heading':block['level']=2
    if kind=='list':block['editor_format']={'list':'Bullets'}
    if kind=='table':
        block['has_header']=True
        if not 1<=rows<=50 or not 1<=columns<=12:raise ValueError('Choose 1–50 rows and 1–12 columns.')
        block['column_count']=columns
        block['rows']=[{'cells':[{'row':ri,'column':ci,'rowspan':1,'colspan':1,'text':'','paragraphs':[{'text':'','runs':[]}]} for ci in range(columns)]} for ri in range(rows)]
    return block


def reorder(document, ids):
    blocks=document.get('picked_blocks',[])
    if len(ids)!=len(blocks) or len(set(ids))!=len(ids) or set(ids)!={b['id'] for b in blocks}:raise ValueError('The block order changed. Try dragging again.')
    lookup={b['id']:b for b in blocks}
    document['picked_blocks']=[lookup[bid] for bid in ids]
    document['use_selected_blocks']=True


def change_table(block, action, index=0):
    from copy import deepcopy
    from services.pe_vendor_selection import table_subset
    rows=len(block['rows']);columns=block['column_count']
    if action=='Remove row':
        if rows<=1:raise ValueError('Keep at least one row.')
        return table_subset(block,[ri for ri in range(rows) if ri!=index],list(range(columns)))
    if action=='Remove column':
        if columns<=1:raise ValueError('Keep at least one column.')
        return table_subset(block,list(range(rows)),[ci for ci in range(columns) if ci!=index])
    result=deepcopy(block)
    def cell(ri,ci):
        return {'row':ri,'column':ci,'rowspan':1,'colspan':1,'text':'','paragraphs':[{'text':'','runs':[]}],'vmerge':None}
    if action=='Add row':
        if rows>=50:raise ValueError('A table can have at most 50 rows.')
        result['rows'].append({'cells':[cell(rows,ci) for ci in range(columns)]})
    elif action=='Add column':
        if columns>=12:raise ValueError('A table can have at most 12 columns.')
        for ri,row in enumerate(result['rows']):row['cells'].append(cell(ri,columns))
        result['column_count']=columns+1
    else:raise ValueError('Unknown table action.')
    result.pop('raw_ooxml',None);result.pop('grid',None)
    return result
