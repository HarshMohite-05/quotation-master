"""Explicit formatting cleanup and conversions on copied vendor content."""
import re
from services.pe_vendor_selection import edit_cell


def clean_text(value, join_lines=False):
    lines = [re.sub(r'[ \t\u00a0]+', ' ', line).strip() for line in value.splitlines()]
    return (' ' if join_lines else '\n').join(line for line in lines if line)


def tidy_blocks(document, join_paragraph_lines=False):
    changes = []
    def tidy(block):
        if block['kind'] == 'table':
            for ri, row in enumerate(block['rows']):
                for cell in row['cells']:
                    if cell.get('vmerge') == 'continue':
                        continue
                    before = cell.get('text', '')
                    after = clean_text(before)
                    if after != before:
                        changes.append({'before': before, 'after': after})
                        edit_cell(block, ri, cell['column'], after)
                    for nested in cell.get('tables', []):
                        tidy(dict(nested, kind='table'))
        elif block['kind'] in {'paragraph', 'heading', 'list'}:
            before = block.get('text', '')
            after = clean_text(before, join_paragraph_lines and block['kind'] == 'paragraph')
            if after != before:
                changes.append({'before': before, 'after': after})
                block.update(text=after, runs=[{'text': after}])
    for block in document.get('picked_blocks', []):
        tidy(block)
    document.setdefault('cleanup_changes', []).extend(changes)
    return changes


def convert_block(block, target, include_header=False):
    """Convert only explicit label/value lines; ambiguous text requires editing."""
    if target == 'Specification table':
        if block['kind'] not in {'paragraph', 'list'}:
            raise ValueError('Choose a paragraph or list to convert into a specification table.')
        pairs = []
        for line in block.get('text', '').splitlines():
            if not line.strip():
                continue
            line = re.sub(r'^\s*(?:[•●▪]|-\s)\s*', '', line)
            label, separator, value = line.partition(':')
            if not separator or not label.strip() or not value.strip():
                raise ValueError('Use one Parameter: Specification pair per line before converting.')
            pairs.append((label.strip(), value.strip()))
        if not pairs:
            raise ValueError('Enter specification lines before converting.')
        from services.pe_block_editor import new_block
        values = ([('Parameter', 'Specification')] if include_header else []) + pairs
        result = new_block('table', len(values), 2)
        result['has_header'] = include_header
        result['id'] = block['id']
        for ri, row_values in enumerate(values):
            for ci, value in enumerate(row_values):
                edit_cell(result, ri, ci, value)
        return result
    if target == 'Table to text':
        if block['kind'] != 'table':
            raise ValueError('Choose a table to convert to text.')
        if any(cell.get('tables') for row in block['rows'] for cell in row['cells']):
            raise ValueError('Keep nested tables as tables to preserve their content.')
        text = '\n'.join(' | '.join(cell.get('text', '') for cell in row['cells']
                                   if cell.get('vmerge') != 'continue') for row in block['rows'])
        return {'id': block['id'], 'kind': 'paragraph', 'text': text, 'runs': [{'text': text}]}
    raise ValueError('Unknown conversion.')
