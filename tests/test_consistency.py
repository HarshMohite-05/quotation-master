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


@pytest.mark.parametrize(('source', 'expected'), [
    ('TDS 10000', 'TDS 10,000'), ('10000', '10,000'), ('TDS: < 10000', 'TDS: < 10,000'),
    ('10000 ppm', '10,000 ppm'), ('10000 mg/lit', '10,000 mg/lit'), ('COD 150000 mg/L', 'COD 1,50,000 mg/L'),
    ('10000-15000', '10,000-15,000'), ('12500.75', '12,500.75'), ('1,50,000', '1,50,000'),
    # Never phone numbers, PIN codes, years, references or codes.
    ('Mob: 9876543210', 'Mob: 9876543210'), ('Tel: 022 25671234', 'Tel: 022 25671234'),
    ('022-25671234', '022-25671234'), ('98200 12345', '98200 12345'), ('Ahmedabad 380015', 'Ahmedabad 380015'),
    ('2026', '2026'), ('12345678901', '12345678901'), ('v10000', 'v10000'),
])
def test_every_number_of_ten_thousand_or_more_takes_commas(source, expected):
    assert tidy(source) == expected


def test_table_number_with_its_unit_in_the_header_takes_commas():
    doc = Document()
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = 'Parameter', 'Value (ppm)'
    table.cell(1, 0).text, table.cell(1, 1).text = 'TDS', '10000'
    apply_to_document(doc)
    assert table.cell(1, 1).text == '10,000'


@pytest.mark.parametrize(('source', 'expected'), [
    ('Utilities at site. e. g. Water, Chemicals etc.', 'Utilities at site, e.g. Water, Chemicals etc.'),
    ('pumps, electrical motors etc., etc.', 'pumps, electrical motors etc.'), ('i. e. the plant', 'i.e. the plant'),
])
def test_unnecessary_full_stops_in_text(source, expected):
    assert tidy(source) == expected


def test_item_tables_drop_final_full_stops_but_terms_tables_keep_sentences():
    doc = Document()
    items = doc.add_table(rows=2, cols=3)
    for cell, text in zip(items.rows[0].cells, ('Sr. No.', 'Equipment Technical Specifications', 'Quantity')):
        cell.text = text
    for cell, text in zip(items.rows[1].cells, ('1', 'Feed pump\nMake: Veer / Equi.\nwith Astral Valves.', '1 Lot.')):
        cell.text = text
    terms = doc.add_table(rows=2, cols=2)
    terms.cell(0, 0).text, terms.cell(0, 1).text = 'Terms', 'Details'
    terms.cell(1, 0).text, terms.cell(1, 1).text = 'Validity', '30 days from the date of offer.'
    apply_to_document(doc)
    assert items.cell(1, 1).text == 'Feed pump\nMake: Veer / Equivalent\nwith Astral Valves'
    assert items.cell(1, 2).text == '1 Lot'
    assert items.cell(0, 0).text == 'Sr. No.'
    assert terms.cell(1, 1).text == '30 days from the date of offer.'


@pytest.mark.parametrize(('source', 'stops', 'expected'), [
    ('Lightning protection.', 'phrases', 'Lightning protection'),
    ('Safe storage of equipment supplied by us at your site.', 'phrases', 'Safe storage of equipment supplied by us at your site'),
    ('Piping is in client scope.', 'phrases', 'Piping is in client scope.'),
    ('The plant is designed to operate at 10 % variation', 'phrases', 'The plant is designed to operate at 10 % variation.'),
    ('Pvt. Ltd.', 'phrases', 'Pvt. Ltd.'), ('civil BOQ etc.', 'phrases', 'civil BOQ etc.'),
    ('The prices are valid for 30 days', 'sentences', 'The prices are valid for 30 days.'),
    ('Available upon request', 'sentences', 'Available upon request'), ('Dear Sir,', 'sentences', 'Dear Sir,'),
])
def test_full_stops_only_where_a_sentence_needs_one(source, stops, expected):
    assert tidy(source, stops=stops) == expected


def test_document_bullets_and_headings():
    doc = Document()
    heading = doc.add_paragraph()
    heading.add_run('Scope of Supply').bold = True
    bullet = doc.add_paragraph('• Lightning protection.')
    body = doc.add_paragraph('The above prices are valid for 30 days from the date of offer')
    apply_to_document(doc)
    assert heading.text == 'Scope of Supply'
    assert bullet.text == '• Lightning protection'
    assert body.text.endswith('date of offer.')


@pytest.mark.parametrize('source', [
    '1W+1S', '1w + 1s', '1 W + 1 S', '1 Working + 1 Standby', '1 working & 1 stand-by',
    '1W/1S', '1W & 1S', '1 W+ 1 S', '1 Working and 1 Stand by', '1W + 1S',
])
def test_working_standby_is_always_written_1w_plus_1s(source):
    assert tidy(source) == '1W + 1S'


def test_working_standby_keeps_its_surroundings():
    assert tidy('(2W/1S)') == '(2W + 1S)'
    assert tidy('Pumps are 1 W+ 1 S.', stops='sentences') == 'Pumps are 1W + 1S.'
    assert tidy('10 W LED') == '10 W LED'
