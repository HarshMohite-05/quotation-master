import pytest
from docx import Document

from services.consistency import apply_to_document, tidy, unit_choices


@pytest.mark.parametrize(('source', 'expected'), [
    # "/" meaning "or" is spaced; "/" meaning "per" is not.
    ('Make: Kirloskar/Lubi/Equi.', 'Make: Kirloskar / Lubi / Equivalent'),
    ('CI/CI, Non clog', 'CI / CI, Non clog'), ('SS316/SS304', 'SS316 / SS304'),
    ('100 mg/L and 20 kg/day', '100 mg/L and 20 kg/day'), ('2.5 m3/hr', '2.5 m3/hr'),
    ('10000 LTR/day', '10,000 LTR/day'), ('M/s. Kothari', 'M/s. Kothari'),
    ('Plot No. 12/A', 'Plot No. 12/A'), ('A/C and N/A', 'A/C and N/A'),
    ('NWTS/26_27/173 dated 16/09/2026', 'NWTS/26_27/173 dated 16/09/2026'),
    ('www.abc.com/a/b', 'www.abc.com/a/b'),
    # Commas in quantities and prices of 10,000 and more, Indian grouping.
    ('Capacity: 13000 – 14000 LTR', 'Capacity: 13,000 – 14,000 LTR'),
    ('10000 L tank', '10,000 L tank'), ('Rs. 150000/-', 'Rs. 1,50,000/-'), ('5000 LTR', '5000 LTR'),
    ('Phone: +91 9876543210', 'Phone: +91 9876543210'), ('Mumbai - 400080', 'Mumbai - 400080'),
    ('Model: AB-12000', 'Model: AB-12000'),
    # One way of writing quantities.
    ('1 lots', '1 Lot'), ('1 LOT', '1 Lot'), ('2 nos', '2 Nos.'), ('1 nos.', '1 No.'), ('2 set', '2 Sets'),
    # Unnecessary punctuation.
    ('Make : Kirloskar ,Lubi ..', 'Make: Kirloskar, Lubi.'), ('with NRV,Astral Piping', 'with NRV, Astral Piping'),
    ('etc., and more', 'etc., and more'), ('Equi. ,2 nos', 'Equivalent, 2 Nos.'),
])
def test_tidy(source, expected):
    assert tidy(source) == expected


def test_table_facts_lose_a_trailing_full_stop_but_abbreviations_keep_theirs():
    assert tidy('Flow: 2.5 m³/h.\nQuantity: 1 No.', spec_lines=True) == 'Flow: 2.5 m³/h\nQuantity: 1 No.'


def test_document_uses_its_most_common_unit_spelling_everywhere():
    choices = unit_choices(['5000 LTR', '2000 Ltr', '3000 LTR', '2.5 m3/hr', '3 m³/h', '4 m3/hr', '10 kw'])
    assert tidy('5000 Ltr tank, 2.5 m³/h pump, 10 KW, 200 Litres', choices) == \
        '5000 LTR tank, 2.5 m³/hr pump, 10 kW, 200 LTR'


def test_document_rewrite_keeps_run_formatting():
    doc = Document()
    paragraph = doc.add_paragraph()
    paragraph.add_run('Make:').bold = True
    paragraph.add_run(' Kirloskar/Lubi, 2 nos')
    cell = doc.add_table(rows=1, cols=1).cell(0, 0)
    cell.paragraphs[0].add_run('Flow: 2.5 m³/h.')
    apply_to_document(doc)
    assert paragraph.text == 'Make: Kirloskar / Lubi, 2 Nos.'
    assert paragraph.runs[0].text == 'Make:' and paragraph.runs[0].bold
    assert cell.text == 'Flow: 2.5 m³/h'
