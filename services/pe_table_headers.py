"""Conservative header recognition shared by vendor preview and export."""
import re


def caption_row(block):
    """True when row 0 is one full-width cell naming the table, e.g. 'TECHNICAL LIMITS'."""
    rows = block.get('rows', [])
    if len(rows) < 2:
        return False
    cells = [cell for cell in rows[0]['cells'] if cell.get('vmerge') != 'continue']
    if len(cells) != 1:
        return False
    cell = cells[0]
    return (cell.get('colspan', 1) >= block.get('column_count', 0) > 1 and cell.get('rowspan', 1) == 1
            and not cell.get('vmerge') and not cell.get('tables')
            and len(cell.get('text', '').strip().splitlines()) == 1)


def header_rows(block):
    rows = block.get('rows', [])
    if not rows:
        return set()
    if caption_row(block):
        # The caption is always styled as a header. "First row is a header" was asked
        # about the caption, so a stored "no" says nothing about the column titles
        # below it; those are recognised on their own.
        below = dict(block, rows=rows[1:])
        below.pop('has_header', None)
        return {0} | {index + 1 for index in _detect(below)}
    if 'has_header' in block:
        return {0} if block['has_header'] else set()
    return _detect(block)


def _detect(block):
    rows = block.get('rows', [])
    if not rows:
        return set()
    explicit = {i for i, row in enumerate(rows) if row.get('repeat_header')}
    if explicit:
        return explicit
    cells = [cell for cell in rows[0]['cells'] if cell.get('vmerge') != 'continue' and cell.get('text', '').strip()]
    if len(cells) < 2 or any(cell.get('rowspan', 1) > 1 for cell in cells):
        return set()
    labels = r'(?:sr\.?\s*no\.?|s\.?\s*no\.?|serial\s*(?:number|no\.?)|description|equipment(?:\s+.*)?|item(?:\s+.*)?|particulars|parameters?|specifications?|technical specifications?|qty\.?|quantity|unit|units|make|model|capacity|moc|material|value|design(?:\s+.*)?|raw water|treated water|inlet|outlet|remarks|details|amount|rate|price)'
    matches = sum(bool(re.fullmatch(labels, re.sub(r'\s+', ' ', cell['text']).strip(), re.I)) for cell in cells)
    if matches >= 2 and matches >= len(cells) / 2:
        return {0}
    # Comparison grid: empty top-left corner, text column titles, row labels below.
    # e.g. '' | Raw Sewage Water (At inlet) | Treated Water (At outlet)
    physical = [cell for cell in rows[0]['cells'] if cell.get('vmerge') != 'continue']
    corner = physical[0] if physical and physical[0].get('column', 0) == 0 else None
    if (corner is not None and not corner.get('text', '').strip() and len(rows) > 1
            and len(cells) == len(physical) - 1 and not any(re.search(r'\d', cell['text']) for cell in cells)
            and any(cell.get('column') == 0 and cell.get('text', '').strip() for cell in rows[1]['cells'])):
        return {0}
    def bold(cell):
        runs = [run for paragraph in cell.get('paragraphs', []) for run in paragraph.get('runs', []) if run.get('text', '').strip()]
        return bool(runs) and all(run.get('bold') for run in runs)
    following = [cell for row in rows[1:] for cell in row['cells'] if cell.get('text', '').strip() and cell.get('vmerge') != 'continue']
    if following and all(bold(cell) for cell in cells) and not all(bold(cell) for cell in following):
        return {0}
    return set()
