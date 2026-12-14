"""Whole-table AI check of the vendor tables in a Plant quotation.

The passage review sees one cell at a time and never sees a cell that holds only
a number, so it cannot notice a broken Sr. No. sequence, a repeated item or a
missing quantity. This check sends each table whole. The AI may correct serial
numbers only (checked here before use); every other problem is reported for a
person to decide.
"""
import hashlib
import json
import re
from pathlib import Path

from ai.pe_report_client import complete

PROMPT = Path(__file__).resolve().parents[1] / 'ai/prompts/table_review.txt'
SERIAL_HEADER = re.compile(
    r'(?:s[rl]?\.?\s*no\.?|sr\.?|sl\.?|s\.?\s*n\.?|serial(?:\s*(?:no\.?|number))?|no\.?|#|item\s*no\.?)', re.I)
# 3, 3., 3), 03, 3.1, 3a, A, iv: shapes a serial number can take.
SERIAL_VALUE = re.compile(r'(?:\d{1,3}(?:\.\d{1,3}){0,2}[a-z]?|[A-Z]|[ivxIVX]{1,5})[.)]?')
PLAIN_NUMBER = re.compile(r'0*(\d{1,3})[.)]?')
CELL_LIMIT = 400


def _clean(text):
    return ' '.join(str(text or '').split())


def _cells(row):
    return [cell for cell in row.get('cells', []) if cell.get('vmerge') != 'continue']


def serial_layout(block):
    """(serial column, header row index) of a table, or None when it has no Sr. No. column."""
    rows = block.get('rows', [])
    for index, row in enumerate(rows[:3]):
        for cell in _cells(row):
            if SERIAL_HEADER.fullmatch(_clean(cell.get('text', '')).casefold()):
                return cell.get('column', 0), index
    # A headerless table numbered down its first column.
    first = [_clean(next((c.get('text', '') for c in _cells(row) if c.get('column', 0) == 0), '')) for row in rows]
    numbered = [value for value in first if PLAIN_NUMBER.fullmatch(value)]
    if len(numbered) >= 2 and len(numbered) >= 0.6 * len([value for value in first if value]):
        return 0, -1
    return None


def serial_cell(row, column):
    for index, cell in enumerate(row.get('cells', [])):
        if (cell.get('column', index) == column and cell.get('vmerge') != 'continue'
                and (cell.get('colspan') or 1) == 1):
            return index, cell
    return None


def tables(snapshot):
    """Every vendor table, nested ones included, with a label and its caption."""
    found = []

    def walk(blocks, path, label, caption=''):
        for index, block in enumerate(blocks):
            if 'rows' not in block:
                text = _clean(block.get('text', ''))
                if text:
                    caption = text[:200]
                continue
            name = f'{label} table {index + 1}'
            found.append({'key': json.dumps(path + [index]), 'path': path + [index],
                          'label': name, 'caption': caption, 'block': block})
            for ri, row in enumerate(block.get('rows', [])):
                for ci, cell in enumerate(row.get('cells', [])):
                    if cell.get('tables'):
                        walk(cell['tables'], path + [index, 'rows', ri, 'cells', ci, 'tables'],
                             f'{name}, row {ri + 1} nested', caption)
            caption = ''

    blocks = snapshot.get('pe_vendor_document', {}).get('picked_blocks', [])
    walk(blocks, ['pe_vendor_document', 'picked_blocks'], 'Technical')
    return found


def table_hash(block):
    rows = [[cell.get('text', '') for cell in row.get('cells', [])] for row in block.get('rows', [])]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


def _request(table):
    block = table['block']
    layout = serial_layout(block)
    rows = []
    for row in block.get('rows', []):
        cells = []
        for cell in _cells(row):
            text = str(cell.get('text', '')).strip()
            if len(text) > CELL_LIMIT:
                text = text[:CELL_LIMIT] + ' …'
            cells.append(text)
        rows.append(cells)
    return {
        'id': table['label'], 'caption': table['caption'],
        'serial_column': None if layout is None else layout[0],
        'header_row': None if layout is None or layout[1] < 0 else layout[1],
        'rows': rows,
    }


def _body_rows(block, layout):
    """Row indexes whose serial cell can hold a number."""
    column, header = layout
    result = []
    for ri, row in enumerate(block.get('rows', [])):
        if ri <= header or row.get('header'):
            continue
        if serial_cell(row, column) is not None:
            result.append(ri)
    return result


def _sequence_ok(values):
    """Plain-number serials must run 1, 2, 3 … ; other schemes are left to the AI."""
    numbers = [PLAIN_NUMBER.fullmatch(value) for value in values if value]
    if not numbers or not all(numbers):
        return True
    return [int(match.group(1)) for match in numbers] == list(range(1, len(numbers) + 1))


def local_serials(block):
    """Renumber a plain 1, 2, 3 … column when its sequence is broken; {row: number}."""
    layout = serial_layout(block)
    if layout is None:
        return {}
    rows = block.get('rows', [])
    numbered = []
    for ri in _body_rows(block, layout):
        value = _clean(serial_cell(rows[ri], layout[0])[1].get('text', ''))
        if value:
            if not PLAIN_NUMBER.fullmatch(value):
                return {}
            numbered.append((ri, value))
    if _sequence_ok([value for _, value in numbered]):
        return {}
    return {ri: str(number) for number, (ri, value) in enumerate(numbered, 1) if value != str(number)}


def check_serials(block, proposed):
    """Keep the AI's serial corrections only if they are well formed and give a clean sequence."""
    layout = serial_layout(block)
    if layout is None or not proposed:
        return {}, None
    rows = block.get('rows', [])
    body = _body_rows(block, layout)
    accepted = {}
    for item in proposed:
        if not isinstance(item, dict):
            continue
        row, value = item.get('row'), _clean(item.get('corrected', ''))
        if not isinstance(row, int) or row not in body or not SERIAL_VALUE.fullmatch(value):
            return {}, 'proposed an invalid serial number'
        accepted[row] = value
    values = [accepted.get(ri, _clean(serial_cell(rows[ri], layout[0])[1].get('text', ''))) for ri in body]
    if not _sequence_ok(values):
        return {}, 'proposed serial numbers that still do not run 1, 2, 3'
    current = {ri: _clean(serial_cell(rows[ri], layout[0])[1].get('text', '')) for ri in body}
    return {ri: value for ri, value in accepted.items() if value != current[ri]}, None


def _ask(table, prompt):
    ok, content, reason = complete([
        {'role': 'system', 'content': prompt},
        {'role': 'user', 'content': json.dumps(_request(table), ensure_ascii=False)},
    ])
    if not ok:
        stop = reason == 'invalid_api_key' or '429' in (content or '')
        return None, content or 'The AI could not check the table.', stop
    try:
        answer = json.loads(re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$', '', content))
        if not isinstance(answer.get('serial_numbers', []), list) or not isinstance(answer.get('issues', []), list):
            raise ValueError
    except (AttributeError, TypeError, ValueError):
        return None, f"{table['label']}: the AI returned an unreadable table check.", False
    return answer, '', False


def check(snapshot, previous=None, available=True, progress=None):
    """Check every vendor table. Returns (results by table key, warnings, stopped).

    A result is {'hash', 'serials': {row: number}, 'issues': [...], 'by': 'ai' | 'local'}.
    Results in previous are reused while their table is unchanged.
    """
    prompt = PROMPT.read_text()
    results = {key: value for key, value in (previous or {}).items()}
    warnings, stopped = [], False
    found = tables(snapshot)
    done = 0
    for table in found:
        block, key = table['block'], table['key']
        digest = table_hash(block)
        if results.get(key, {}).get('hash') == digest and results[key].get('by') == 'ai':
            done += 1
            if progress:
                progress(done)
            continue
        fallback = {'hash': digest, 'serials': local_serials(block), 'issues': [], 'by': 'local'}
        if not available or stopped:
            results[key] = fallback
            continue
        answer, error, stop = _ask(table, prompt)
        if answer is None:
            warnings.append(error)
            stopped = stopped or stop
            results[key] = fallback
            continue
        serials, problem = check_serials(block, answer.get('serial_numbers', []))
        if problem:
            warnings.append(f"{table['label']}: the AI {problem}, so the numbers were corrected in order instead.")
            serials = fallback['serials']
        elif not serials and fallback['serials']:
            # The AI missed a broken plain sequence; renumber it in order.
            serials = fallback['serials']
        issues = []
        for item in answer.get('issues', []):
            if isinstance(item, dict) and isinstance(item.get('issue'), str) and item['issue'].strip():
                row = item.get('row')
                where = f"{table['label']}, row {row + 1}" if isinstance(row, int) and row >= 0 else table['label']
                issue = {'label': where, 'issue': item['issue'].strip(),
                         'suggestion': str(item.get('suggestion') or '').strip()}
                if issue not in issues:
                    issues.append(issue)
        results[key] = {'hash': digest, 'serials': serials, 'issues': issues, 'by': 'ai'}
        done += 1
        if progress:
            progress(done)
    # Forget tables no longer in the quotation.
    keys = {table['key'] for table in found}
    return {key: value for key, value in results.items() if key in keys}, warnings, stopped


def serial_changes(snapshot, results):
    """Proposed Sr. No. corrections as review changes, in document order."""
    changes = []
    for table in tables(snapshot):
        result = results.get(table['key'])
        if not result or result.get('hash') != table_hash(table['block']):
            continue
        layout = serial_layout(table['block'])
        if layout is None:
            continue
        rows = table['block'].get('rows', [])
        for row, value in sorted((int(r), v) for r, v in result.get('serials', {}).items()):
            located = serial_cell(rows[row], layout[0]) if row < len(rows) else None
            if located is None:
                continue
            index, cell = located
            changes.append({
                'id': f"sr:{table['key']}:{row}",
                'path': table['path'] + ['rows', row, 'cells', index, 'text'],
                'label': f"{table['label']}, row {row + 1} · Sr. No.",
                'text': cell.get('text', ''), 'corrected': value,
            })
    return changes
