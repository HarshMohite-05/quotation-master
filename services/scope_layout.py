"""AI layout of Scope of Supply specification cells in the house style.

The house style (from the company's final quotation sample) puts the item name
on line 1 and one "Label: value" fact on each later line, Make first. The AI
only rearranges the vendor's words; layout_error rejects any answer that drops,
adds or changes a word, number or brand.
"""
import json
import re
from collections import Counter
from pathlib import Path

from ai.pe_report_client import complete
from documents.client_ready import SCOPE_TITLE, is_scope_header

PROMPT = Path(__file__).resolve().parents[1] / 'ai/prompts/scope_table_layout.txt'

# Words the AI may add as a label in front of the vendor's value.
LABEL_WORDS = {
    'make', 'brand', 'type', 'model', 'motor', 'flow', 'head', 'capacity', 'media', 'moc',
    'material', 'size', 'speed', 'operation', 'housing', 'wiring', 'equipment', 'vessel',
    'tank', 'dosing', 'pump', 'power', 'rating', 'pressure', 'spacing', 'length', 'includes',
    'accessories', 'valves', 'valve', 'header', 'piping', 'construction', 'range', 'connection',
    'application', 'remarks', 'control', 'panel', 'quantity', 'details', 'membrane', 'filter',
}
# Joining words that may disappear when a fact moves onto its own labelled line.
JOINERS = {'with', 'and', 'of'}
LABEL = re.compile(r'^([A-Za-z][A-Za-z /()&-]{0,40}?)\s*:\s*')


def _tokens(text):
    words = [word.casefold() for word in re.findall(r'[A-Za-z]+|\d+(?:\.\d+)?', text)]
    # "m3/hr" and "m3/h" are the same unit; the house style writes "m3/h".
    return Counter('h' if word == 'hr' else word for word in words)


def scope_cell_paths(snapshot):
    """Paths of the specification cells of every Scope of Supply table picked from the vendor."""
    paths = set()

    def tables(blocks, base, in_scope=False):
        for index, block in enumerate(blocks):
            if 'rows' not in block:
                text = block.get('text', '').strip()
                if text:
                    in_scope = bool(SCOPE_TITLE.fullmatch(text))
                continue
            rows = block.get('rows', [])
            header = None
            for row_index, row in enumerate(rows[:2]):
                cells = [cell for cell in row.get('cells', []) if cell.get('vmerge') != 'continue']
                if len(cells) == 1 and SCOPE_TITLE.fullmatch(cells[0].get('text', '').strip()):
                    in_scope = True
                if len(cells) == 3 and is_scope_header(*(cell.get('text', '') for cell in cells), in_scope=in_scope):
                    header = row_index
                    break
            for row_index, row in enumerate(rows):
                for cell_index, cell in enumerate(row.get('cells', [])):
                    path = base + [index, 'rows', row_index, 'cells', cell_index]
                    if (header is not None and row_index > header and cell.get('column') == 1
                            and cell.get('vmerge') != 'continue' and (cell.get('colspan') or 1) == 1):
                        paths.add(tuple(path + ['text']))
                    if cell.get('tables'):
                        tables(cell['tables'], path + ['tables'], in_scope)
            in_scope = False

    tables(snapshot.get('pe_vendor_document', {}).get('picked_blocks', []), ['pe_vendor_document', 'picked_blocks'])
    return paths


def layout_error(before, after):
    """Return why a laid-out cell is unsafe, or None when it keeps the vendor's content."""
    if not isinstance(after, str) or not after.strip():
        return 'returned an empty cell'
    lines = [line.strip() for line in after.strip().split('\n')]
    if not all(lines):
        return 'added a blank line'
    title, original_title = lines[0], before.strip().split('\n')[0]
    title_tokens, original_tokens = list(_tokens(title).elements()), _tokens(original_title)
    if not title_tokens or LABEL.match(title):
        return 'changed the item name'
    # The item name must start the original first line, word for word.
    words = [w.casefold() for w in re.findall(r'[A-Za-z]+|\d+(?:\.\d+)?', title)]
    original_words = [w.casefold() for w in re.findall(r'[A-Za-z]+|\d+(?:\.\d+)?', original_title)]
    if original_words[:len(words)] != words or not original_tokens:
        return 'changed the item name'
    body, labels = Counter(), Counter()
    body.update(_tokens(title))
    for line in lines[1:]:
        label = LABEL.match(line)
        if not label:
            # A plain description line is allowed, as in the sample's Blower Piping row.
            body.update(_tokens(line))
            continue
        label_words = _tokens(label.group(1))
        if len(list(label_words.elements())) > 3:
            return 'used an unexpected label'
        labels.update(label_words)
        body.update(_tokens(line[label.end():]))
    expected = _tokens(before)
    added = body - expected
    if added:
        return 'added ' + ', '.join(sorted(added))
    dropped = expected - body - labels
    dropped = Counter({word: count for word, count in dropped.items() if word not in JOINERS})
    if dropped:
        return 'dropped ' + ', '.join(sorted(dropped))
    invented = Counter({word: count for word, count in (labels - expected).items() if word not in LABEL_WORDS})
    if invented:
        return 'used an unexpected label'
    return None


def _batches(cells):
    batch, size = [], 0
    for cell in cells:
        if batch and (len(batch) >= 8 or size + len(cell['text']) > 2400):
            yield batch
            batch, size = [], 0
        batch.append(cell)
        size += len(cell['text'])
    if batch:
        yield batch


def layout(cells, progress=None):
    """Lay out [{'id', 'text'}] cells. Returns ({id: text}, warnings, finished_ids, stopped)."""
    prompt = PROMPT.read_text()
    results, warnings, finished = {}, [], set()
    pending = list(reversed(list(_batches(cells))))
    while pending:
        batch = pending.pop()
        ok, content, reason = complete([
            {'role': 'system', 'content': prompt},
            {'role': 'user', 'content': json.dumps([{'id': c['id'], 'text': c['text']} for c in batch], ensure_ascii=False)},
        ])
        if not ok:
            if reason == 'response_truncated' and len(batch) > 1:
                middle = len(batch) // 2
                pending.extend([batch[middle:], batch[:middle]])
                continue
            warnings.append(content or 'The AI could not lay out the scope table.')
            if reason == 'invalid_api_key' or '429' in (content or ''):
                return results, warnings, finished, True
            continue
        try:
            answer = json.loads(re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$', '', content))
            laid_out = {str(item['id']): item['text'] for item in answer['cells'] if isinstance(item, dict)}
        except (AttributeError, KeyError, TypeError, ValueError):
            if len(batch) > 1:
                middle = len(batch) // 2
                pending.extend([batch[middle:], batch[:middle]])
            else:
                warnings.append(f"{batch[0]['label']}: the AI returned an unreadable table layout.")
                finished.add(batch[0]['id'])
            continue
        for cell in batch:
            text = laid_out.get(cell['id'])
            if text is None:
                continue
            text = '\n'.join(line.strip() for line in str(text).replace('\r', '').strip().split('\n'))
            error = layout_error(cell['text'], text)
            if error:
                warnings.append(f"{cell['label']}: the table layout was not used because it {error}.")
            elif text != cell['text']:
                results[cell['id']] = text
            finished.add(cell['id'])
        missing = [cell for cell in batch if cell['id'] not in finished]
        if missing and len(missing) < len(batch):
            pending.append(missing)
        elif missing:
            for cell in missing:
                warnings.append(f"{cell['label']}: the AI did not return a table layout.")
                finished.add(cell['id'])
        if progress:
            progress(len(finished))
    return results, warnings, finished, False
