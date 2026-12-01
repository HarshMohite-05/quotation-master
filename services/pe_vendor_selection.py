"""Explicit source-block selection for Plant quotations."""
from copy import deepcopy
from services.pe_vendor_blocks import is_locked


def section_groups(document):
    """Group mixed blocks under top-level headings, in source order."""
    groups = []
    current = None
    for block in document.get('blocks', []):
        if block['kind'] == 'spacer':
            continue
        if current is None or (block['kind'] == 'heading' and block.get('level', 2) <= current['level']):
            current = {'id': block['id'], 'title': block.get('text', '').strip() or 'Untitled content',
                       'level': block.get('level', 2) if block['kind'] == 'heading' else 99,
                       'block_ids': []}
            groups.append(current)
        current['block_ids'].append(block['id'])
    return groups


def select_range(document, first_id, last_id):
    ids = [block['id'] for block in document['blocks']]
    first, last = ids.index(first_id), ids.index(last_id)
    return add_blocks(document, ids[min(first, last):max(first, last)+1])


def add_blocks(document, block_ids):
    picked = document.setdefault('picked_blocks', [])
    existing = {b['id'] for b in picked}
    new_blocks = []
    added = 0
    for block in document['blocks']:
        if block['id'] in block_ids and block['id'] not in existing and not is_locked(block) and block['kind'] != 'spacer':
            copied=deepcopy(document.get('unpicked_edits', {}).get(block['id'], block))
            # Insert returning source blocks before their next selected neighbour.
            # Keep the relative order of already selected/custom content intact.
            source_order={source['id']:index for index,source in enumerate(document['blocks'])}
            position=next((i for i,item in enumerate(picked) if item['id'] in source_order and source_order[item['id']]>source_order[block['id']]),len(picked))
            picked.insert(position,copied)
            new_blocks.append(copied)
            existing.add(block['id'])
            added += 1
    if added:
        document['use_selected_blocks'] = True
        from services.pe_picked_cleanup import cleanup,vendor_abbreviation
        cleanup({'picked_blocks':new_blocks,'cleanup_changes':document.setdefault('cleanup_changes',[])},vendor_abbreviation(document),'NWTS')
    return added


def remove_block(document, block_id):
    for block in document.get('picked_blocks', []):
        if block['id']==block_id:
            document.setdefault('unpicked_edits', {})[block_id]=deepcopy(block)
    document['picked_blocks'] = [b for b in document.get('picked_blocks', []) if b['id'] != block_id]
    document['use_selected_blocks'] = True


def table_subset(block, row_indices, column_indices):
    """Project a table while retaining selected parts of merged cells and origin content."""
    rows=sorted(set(row_indices));columns=sorted(set(column_indices))
    if not rows or not columns:raise ValueError('Select at least one row and one column.')
    if rows[0]<0 or rows[-1]>=len(block['rows']) or columns[0]<0 or columns[-1]>=block['column_count']:
        raise ValueError('Table selection is outside the source dimensions.')
    result=deepcopy(block);result['rows']=[{'cells':[], 'repeat_header':block['rows'][ri].get('repeat_header',False)} for ri in rows];result['column_count']=len(columns)
    if block.get('has_header') and 0 not in rows:result['has_header']=False
    for source_row in block['rows']:
        for cell in source_row['cells']:
            if cell.get('vmerge')=='continue':continue
            retained_rows=[r for r in rows if cell['row']<=r<cell['row']+cell.get('rowspan',1)]
            retained_columns=[c for c in columns if cell['column']<=c<cell['column']+cell.get('colspan',1)]
            if not retained_rows or not retained_columns:continue
            target=deepcopy(cell);target.update(row=rows.index(retained_rows[0]),column=columns.index(retained_columns[0]),rowspan=len(retained_rows),colspan=len(retained_columns),vmerge=None)
            result['rows'][target['row']]['cells'].append(target)
    result['text']='\n'.join('\t'.join(c['text'] for c in row['cells']) for row in result['rows'])
    result.pop('raw_ooxml',None);result.pop('grid',None)
    return result


def edit_cell(block,row,column,text):
    cell=next(c for c in block['rows'][row]['cells'] if c['column']==column and c.get('vmerge')!='continue')
    cell['text']=text;cell['paragraphs']=[{'text':text,'runs':[{'text':text}]}]
    block['text']='\n'.join('\t'.join(c['text'] for c in r['cells'] if c.get('vmerge')!='continue') for r in block['rows'])
    block.pop('raw_ooxml',None)
