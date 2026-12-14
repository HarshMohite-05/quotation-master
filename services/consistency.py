"""House writing conventions applied to every line of a Plant quotation.

- "/" meaning "or" has a space on each side (Kirloskar / Lubi, CI / CI);
  "/" meaning "per" in a unit has none (m³/h, mg/L, kg/day).
- Every number of 10,000 and more takes commas, in the Indian grouping the
  price schedule uses (10,000; 1,50,000).
- Stray punctuation is removed (.., " .", "Make : X", "a,b").
- The same thing is written the same way everywhere: 1 Lot, 1 No. / 2 Nos.,
  1 Set / 2 Sets, and each unit in the one spelling the document uses most.

Phone numbers, PIN codes, references, dates, model codes, URLs and e-mail
addresses are left alone.
"""
import re
from collections import Counter
from difflib import SequenceMatcher

# ---------------------------------------------------------------- slashes
_UNIT_NUMERATOR = r'(?:N?m[³²23]?|cum|L|l|ltr|lit|mg|µg|ug|kg|gm|g|mm|cm|km|mtr|kW|kWh|W|gal|KL|kl|ML|ppm|cfm|Nos?)'
_UNIT_DENOMINATOR = r'(?:hrs?|hour|h|day|d|min|sec|s|m[³²23]?|L|l|ltrs?|lit|litres?|liters?|kg|cm[²2]?|kWh|month|annum|year|unit|set|no)'
_UNIT_SLASH = re.compile(
    r'(?<![A-Za-z])(' + _UNIT_NUMERATOR + r')\s*/\s*(' + _UNIT_DENOMINATOR + r')(?![A-Za-z])', re.I)
_PROTECT = re.compile(
    r'https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.-]+|\bNWTS/\S+|\b\d{1,4}/\d{1,2}/\d{2,4}\b'
    r'|(?:[A-Za-z]:[\\/]|(?<!\S)/)[\w./\\-]+|\b[\w.-]+/(?:[\w.-]+/)*[\w.-]+\.[A-Za-z]{2,5}\b')
# Word / word, where each side has at least two letters (not 12/A, A/C or N/A).
_OR_SLASH = re.compile(r'(?<=[\w.)])[ \t]*/[ \t]*(?=[\w(])')


def _hold(text, pattern, store):
    def keep(match):
        store.append(match.group())
        return f'{len(store) - 1}'
    return pattern.sub(keep, text)


def _release(text, store):
    for index in range(len(store) - 1, -1, -1):
        text = text.replace(f'{index}', store[index])
    return text


def space_slashes(text):
    store = []
    text = _hold(text, _PROTECT, store)
    # A unit's "per" slash becomes a placeholder, so it is never spaced.
    text = _UNIT_SLASH.sub(lambda m: f'{m.group(1)}\ue004{m.group(2)}', text)

    def alternative(match):
        before = re.search(r'[\w.()-]*$', text[:match.start()]).group()
        after = re.match(r'[\w.()-]*', text[match.end():]).group()
        if len(re.findall(r'[A-Za-z]', before)) < 2 or len(re.findall(r'[A-Za-z]', after)) < 2:
            return match.group()
        return ' / '
    text = _OR_SLASH.sub(alternative, text).replace('\ue004', '/')
    return _release(text, store)


# ---------------------------------------------------------------- numbers
_AFTER_NUMBER_UNIT = (
    r'(?:L|ltrs?|LTRS?|Ltrs?|litres?|liters?|lit|KL|KLD|MLD|LPH|LPD|L/h|L/day|m[³²23]|cum|mm|cm|mtrs?|m|km|kgs?|gms?|g|'
    r'tons?|tonnes?|MT|ppm|mg/L|Nos?\.?|No\.|sq\.?\s?ft|sft|cft|rpm|W|kW|kVA|HP|gallons?|GPD|days?|hrs?|hours?|units?|Lots?|sets?)'
)
_BIG_NUMBER = re.compile(
    r'(?<![\w.,/])(?<![A-Za-z]-)(\d{5,})(\.\d+)?'
    r'(?=\s*(?:(?:-|–|—|to)\s*\d[\d,]*(?:\.\d+)?\s*)?' + _AFTER_NUMBER_UNIT + r'(?![A-Za-z]))', re.I)
_MONEY = re.compile(r'((?:₹|Rs\.?|INR)\s*)(\d{5,})(?=\b|\.\d|/-)')


def indian_grouping(digits):
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ','.join(groups + [tail])


# Any other number of 10,000 or more. Not phone numbers (+91, "022 2567 1234",
# lines that say Tel / Mobile), PIN codes (six digits with no unit), references,
# dates, decimals already grouped, model codes (AB-12000) or numbers of 10+ digits.
_ANY_BIG = re.compile(r'(?<![\w.,/+])(?<![A-Za-z]-)(\d{5,9})(\.\d+)?(?![\w,]|/\d|\.\d)')
_PHONE_LINE = re.compile(r'\b(?:tel|telephone|ph|phone|mob|mobile|cell|fax|contact\s*no|whatsapp)\b|\+\s?\d', re.I)


def _group_any(line):
    if _PHONE_LINE.search(line):
        return line

    def replace(match):
        digits = match.group(1)
        before, after = line[:match.start()], line[match.end():]
        if len(digits) == 6:
            return match.group()          # a PIN code unless a unit says otherwise (handled above)
        if re.search(r'(?:^|[^\d,])0\d{1,4}[ -]$', before) or re.search(r'\d $', before) or re.match(r' \d', after):
            return match.group()          # a phone number written in groups
        return indian_grouping(digits) + (match.group(2) or '')
    return _ANY_BIG.sub(replace, line)


def group_thousands(text):
    text = _MONEY.sub(lambda m: m.group(1) + indian_grouping(m.group(2)), text)
    text = _BIG_NUMBER.sub(lambda m: indian_grouping(m.group(1)) + (m.group(2) or ''), text)
    return '\n'.join(_group_any(line) for line in text.split('\n'))


# ---------------------------------------------------------------- punctuation
_ABBREVIATION_END = re.compile(r'(?:\b(?:No|Nos|etc|Ltd|Pvt|Co|Inc|Sr|Dr|Mr|Mrs|Ms|St|viz|approx|i\.e|e\.g)\.)$', re.I)


# A line is a sentence when it has a verb of its own; then it ends with a full stop.
# A phrase ("Lightning protection", "1 Lot", "Feed pump with NRV") does not.
_FINITE_VERB = re.compile(
    r'\b(?:is|are|was|were|be|been|will|shall|would|should|can|could|may|might|must|has|have|had|'
    r'does|do|did|needs?|requires?|includes?|means|remains?|consists?|operates?|becomes?|gets?|takes?|'
    r'applies|apply|depends|vary|varies)\b', re.I)


def is_sentence(line):
    words = re.findall(r'[A-Za-z]+', line)
    return len(words) >= 4 and bool(_FINITE_VERB.search(line))


def _drop_final_stop(line):
    stripped = line.rstrip()
    if (stripped.endswith('.') and not stripped.endswith('...') and not _ABBREVIATION_END.search(stripped)
            and not is_sentence(stripped)):
        return stripped[:-1]
    return line


def _add_final_stop(line):
    stripped = line.rstrip()
    if is_sentence(stripped) and re.search(r'[A-Za-z0-9)%]$', stripped):
        return stripped + '.' + line[len(stripped):]
    return line


def tidy_punctuation(text, spec_lines=False, item_cell=False, stops=None):
    text = re.sub(r'(?<!\.)\.\.(?!\.)', '.', text)            # ".." but not "..."
    text = re.sub(r'\b([eE])\.\s+g\.', r'\1.g.', text)            # "e. g." -> "e.g."
    text = re.sub(r'\b([iI])\.\s+e\.', r'\1.e.', text)            # "i. e." -> "i.e."
    text = re.sub(r'(?<=[A-Za-z)])\.(\s+)(?=(?:e\.g\.|i\.e\.))', r',\1', text)   # "at site. e.g." -> "at site, e.g."
    text = re.sub(r'\betc\.(?:,?\s*etc\.)+', 'etc.', text, flags=re.I)  # "etc., etc." -> "etc."
    text = re.sub(r',\s*,', ',', text)
    text = re.sub(r'(?<!etc)(?<!\b[A-Z])\.\s*,', ',', text)    # "Equivalent.," -> "Equivalent,"
    text = re.sub(r'[ \t]+([,;])', r'\1', text)
    text = re.sub(r'(?<=[A-Za-z)])[ \t]+\.(?=\s|$)', '.', text)
    text = re.sub(r'(?<=[A-Za-z)\d])[ \t]+:(?=[ \t]*\S)', ':', text)   # "Make : Kirloskar"
    text = re.sub(r'::+', ':', text)
    text = re.sub(r'(?<=[A-Za-z]),(?=[A-Za-z(])', ', ', text)
    text = re.sub(r'(?<=[A-Za-z)]),(?=\d)', ', ', text)   # "Equivalent,2 Nos." (never inside 10,000)
    text = re.sub(r'(?<=[A-Za-z]):(?=[A-Za-z(])', ': ', text)
    text = re.sub(r'(?<=\S)[ \t]{2,}(?=\S)', ' ', text)
    if spec_lines:
        lines = []
        for line in text.split('\n'):
            stripped = line.rstrip()
            # "Flow: 2.5 m³/h." -> "Flow: 2.5 m³/h" (a table fact, not a sentence).
            if (re.match(r'^[^:\n]{1,45}:\s*\S', stripped) and stripped.endswith('.')
                    and not stripped.endswith('...') and not _ABBREVIATION_END.search(stripped)
                    and stripped.count('. ') == 0):
                line = stripped[:-1]
            lines.append(line)
        text = '\n'.join(lines)
    if item_cell:
        # An item, specification or quantity in a Sr. No. / Quantity / Price table is
        # a phrase: "1 Lot", "... Astral Valves", never "1 Lot.".
        stops = 'phrases'
    if stops == 'phrases':      # list items and item-table cells: phrases lose it, sentences keep it
        text = '\n'.join(_add_final_stop(_drop_final_stop(line)) for line in text.split('\n'))
    elif stops == 'sentences':  # body text and terms: a sentence missing its full stop gets one
        text = '\n'.join(_add_final_stop(line) for line in text.split('\n'))
    return text


# ---------------------------------------------------------------- one way of writing
_LOT = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(?:lots?)\b(?!\s+of\b)', re.I)
_NOS = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(?:nos?|numbers?|nr|no)\b\.?(?![\w/])', re.I)
_SETS = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(?:sets?)\b(?![\w/])', re.I)


def _count(number):
    try:
        return float(number.replace(',', ''))
    except ValueError:
        return 2


# Working + standby: "1w+1s", "1 W + 1 S", "1 Working & 1 Standby", "1W/1S" -> "1W + 1S".
_DUTY_STANDBY = re.compile(
    r'(?<![\w.])(\d+)\s*(?:W|working|work(?:ing)?\s*unit)\b\.?\s*(?:\+|&|and|/|,|plus)\s*'
    r'(\d+)\s*(?:S|stand\s*-?\s*by|stand-by|stby|sby)\b', re.I)


def quantity_words(text):
    text = _DUTY_STANDBY.sub(lambda m: f'{m.group(1)}W + {m.group(2)}S', text)
    text = _LOT.sub(lambda m: f'{m.group(1)} Lot', text)
    text = re.sub(r'\bLots\b(?!\s+of\b)', 'Lot', text, flags=re.I)
    text = _NOS.sub(lambda m: f"{m.group(1)} {'No.' if _count(m.group(1)) == 1 else 'Nos.'}", text)
    text = _SETS.sub(lambda m: f"{m.group(1)} {'Set' if _count(m.group(1)) == 1 else 'Sets'}", text)
    return text


# Unit spellings that mean the same thing. The document's most common spelling wins.
UNIT_FAMILIES = {
    'litre': r'ltrs?|litres?|liters?|lit|L',
    'flow_hour': r'm[³3]\s*/\s*(?:hr|hrs|hour|h)|cum\s*/\s*(?:hr|h)|m[³3]ph',
    'flow_day': r'm[³3]\s*/\s*(?:day|d)|cum\s*/\s*day',
    'kld': r'kld',
    'mld': r'mld',
    'lph': r'lph|l\s*/\s*(?:hr|h)',
    'kg': r'kgs?',
    'mm': r'mm',
    'kw': r'kw',
    'hp': r'hp',
    'rpm': r'rpm',
    'ppm': r'ppm',
    'mg_l': r'mg\s*/\s*l(?:tr)?',
}
# Fixed spellings for SI-style units whose case is never a matter of taste.
FIXED = {'kld': 'KLD', 'mld': 'MLD', 'kg': 'kg', 'mm': 'mm', 'kw': 'kW', 'hp': 'HP',
         'rpm': 'rpm', 'ppm': 'ppm', 'mg_l': 'mg/L'}
_FAMILY = {
    name: re.compile(r'(?<=\d)(\s*)(' + pattern + r')(?![A-Za-z²³/])', re.I if name != 'litre' else 0)
    for name, pattern in UNIT_FAMILIES.items()
}
# "L" alone counts as litre only in upper case; "ltr" and friends in any case.
_FAMILY['litre'] = re.compile(r'(?<=\d)(\s*)((?i:ltrs?|litres?|liters?|lit)(?![A-Za-z²³])|L(?![A-Za-z²³/]))')


def unit_choices(texts):
    """The spelling of each unit the document uses most often."""
    seen = {name: Counter() for name in _FAMILY}
    order = {name: [] for name in _FAMILY}
    for text in texts:
        for name, pattern in _FAMILY.items():
            for match in pattern.finditer(text):
                form = re.sub(r'\s+', '', match.group(2)).replace('3/', '³/')
                if form.startswith('m3'):
                    form = 'm³' + form[2:]
                seen[name][form] += 1
                if form not in order[name]:
                    order[name].append(form)
    choices = {}
    for name, counts in seen.items():
        if name in FIXED:
            choices[name] = FIXED[name]
        elif counts:
            best = max(counts.values())
            choices[name] = next(form for form in order[name] if counts[form] == best)
    return choices


def unify_units(text, choices):
    for name, pattern in _FAMILY.items():
        if name in choices:
            text = pattern.sub(lambda m, chosen=choices[name]: ' ' + chosen, text)
    return text


def tidy(text, choices=None, spec_lines=False, item_cell=False, stops=None):
    """Every convention above, in a safe order."""
    if not text or not re.search(r'\S', text):
        return text
    from services.text_formatting import format_short_forms
    text = format_short_forms(text)
    text = quantity_words(text)
    if choices:
        text = unify_units(text, choices)
    text = space_slashes(text)
    text = group_thousands(text)
    return tidy_punctuation(text, spec_lines=spec_lines, item_cell=item_cell, stops=stops)


# ---------------------------------------------------------------- Word documents
def _plain_runs(paragraph):
    from docx.oxml.ns import qn
    allowed = {qn('w:rPr'), qn('w:t'), qn('w:tab'), qn('w:br')}
    return all(child.tag in allowed for run in paragraph.runs for child in run._r)


def rewrite_paragraph(paragraph, function):
    """Apply a text function to a paragraph, keeping each character's run formatting."""
    runs = paragraph.runs
    if not runs or paragraph._p.xpath('.//w:hyperlink | .//w:fldChar | .//w:fldSimple | .//w:drawing | .//w:pict'):
        return False
    old = ''.join(run.text for run in runs)
    new = function(old)
    if new == old:
        return False
    if not _plain_runs(paragraph):
        return False
    owner = [index for index, run in enumerate(runs) for _ in run.text]
    pieces = [''] * len(runs)
    for tag, a, b, c, d in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == 'equal':
            for offset in range(b - a):
                pieces[owner[a + offset]] += new[c + offset]
        elif c < d:
            # Inserted or replaced text takes the formatting of the text it replaces.
            target = owner[a] if a < len(owner) else (owner[a - 1] if a else 0)
            pieces[target] += new[c:d]
    for run, text in zip(runs, pieces):
        if run.text != text:
            run.text = text
    return True


def _paragraphs(doc):
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    for element in doc.element.body.iter(qn('w:p')):
        yield Paragraph(element, doc._body)


def apply_to_document(doc):
    """Make the whole document follow the conventions; returns the number of lines changed."""
    from docx.oxml.ns import qn
    paragraphs = list(_paragraphs(doc))
    choices = unit_choices(p.text for p in paragraphs)
    items = _item_cell_paragraphs(doc)
    changed = 0
    for paragraph in paragraphs:
        in_table = any(parent.tag == qn('w:tc') for parent in paragraph._p.iterancestors())
        item = paragraph._p in items
        stops = 'phrases' if item or _is_list_item(paragraph) else (None if _is_heading(paragraph) else 'sentences')
        if rewrite_paragraph(paragraph, lambda text: tidy(text, choices, spec_lines=in_table, stops=stops)):
            changed += 1
    return changed


def _is_list_item(paragraph):
    properties = paragraph._p.pPr
    style = paragraph.style.name if paragraph.style is not None else ''
    return bool((properties is not None and properties.numPr is not None) or 'List' in style
                or re.match(r'\s*[•▪●◦·\-–]\s', paragraph.text))


def _is_heading(paragraph):
    style = paragraph.style.name if paragraph.style is not None else ''
    runs = [run for run in paragraph.runs if run.text.strip()]
    return (style.startswith(('Heading', 'Title', 'Subtitle')) or paragraph.text.strip().endswith(':')
            or (runs and all(run.bold for run in runs))
            or any(run.font.size and run.font.size.pt >= 14 for run in runs))


_ITEM_HEADER = re.compile(
    r'(?:s[rl]?\.?\s*no\.?|sr\.?|sl\.?|serial(?:\s*(?:no\.?|number))?|no\.?|qty\.?|quantity|nos?\.?|units?|'
    r'amount(?:\s*\(.*\))?|price(?:\s*\(.*\))?|rate(?:\s*\(.*\))?)', re.I)


def _item_cell_paragraphs(doc):
    """Paragraphs in the body rows of item tables: those with a Sr. No., Quantity or Price column."""
    from docx.oxml.ns import qn
    found = set()
    for table in doc.element.body.iter(qn('w:tbl')):
        rows = table.findall(qn('w:tr'))
        header = None
        for index, row in enumerate(rows[:3]):
            texts = [' '.join(''.join(t.text or '' for t in cell.iter(qn('w:t'))).split())
                     for cell in row.findall(qn('w:tc'))]
            if any(_ITEM_HEADER.fullmatch(text) for text in texts if text):
                header = index
                break
        if header is None:
            continue
        for row in rows[header + 1:]:
            for cell in row.findall(qn('w:tc')):
                # Only this table's own cells; nested tables are judged on their own.
                for paragraph in cell.findall(qn('w:p')):
                    found.add(paragraph)
    return found
