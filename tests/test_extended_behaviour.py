import io
import json
from pathlib import Path
import pytest
from docx import Document
from models.quotation import Quotation
from models.revision import QuotationRevision
from documents.context import DocumentContext
from documents.builder import generate_docx_bytes


@pytest.mark.parametrize('fmt', ['plant_equipment', 'miscellaneous', 'commercial'])
def test_format_long_tables_and_typography(fmt):
    q = Quotation(id=1, quotation_number='NWTS/26_27/005', quotation_format=fmt, city='mumbai')
    snap = {'subject': '130 KLD MBBR STP', 'date': '2026-09-16',
            'customer': {'company_name': 'Synthetic Test Customer'},
            'technical': {'process': 'Reviewed process. ' * 300},
            'agreement_terms': [{'title': 'Fixed agreement', 'text': 'Approved wording'}],
            'pricing_items': [{'item_type': 'pricing', 'item_name': 'System', 'rate': '1593000', 'quantity': '1'}]}
    rev = QuotationRevision(id=1, quotation_id=1, revision_number=0, snapshot_data=json.dumps(snap))
    ctx = DocumentContext.from_quotation_and_revision(q, rev, [])
    data = generate_docx_bytes(ctx)
    doc = Document(io.BytesIO(data))
    assert ctx.quotation_date == '16/09/2026'
    assert ctx.financials['tax_amount'] == 0
    if fmt == 'commercial':
        assert not any('AGREEMENT' in p.text.upper() for p in doc.paragraphs)
        assert any(len(t.columns) == 3 for t in doc.tables)
    for p in doc.paragraphs:
        for r in p.runs: assert r.font.name == 'Times New Roman'


def test_ai_rejects_numeric_changes(monkeypatch):
    import ai.language_review as module
    class Client:
        is_available = True
        def chat_completion(self, *args, **kwargs): return True, 'Capacity: 140 KLD', None
    monkeypatch.setattr(module, 'default_ai_client', Client())
    assert not module.improve_quotation_language('Capacity: 130 KLD')['success']


@pytest.mark.parametrize('fmt', ['plant_equipment', 'miscellaneous', 'commercial'])
def test_export_template_without_table_grid(tmp_path, fmt):
    from docx.oxml.ns import qn
    template = Document()
    style = template.styles['Table Grid']
    style.element.getparent().remove(style.element)
    template_path = tmp_path / 'letterhead.docx'
    template.save(template_path)
    q = Quotation(id=1, quotation_number='NWTS/26_27/005', quotation_format=fmt, city='ahmedabad')
    snapshot = {'subject': 'Test Plant', 'pricing_items': [
        {'item_name': 'Test Plant', 'rate': '100', 'quantity': '1'}]}
    revision = QuotationRevision(id=1, quotation_id=1, revision_number=0,
                                snapshot_data=json.dumps(snapshot))
    context = DocumentContext.from_quotation_and_revision(q, revision, [])
    context.template_path = str(template_path)
    document = Document(io.BytesIO(generate_docx_bytes(context)))
    assert document.tables
    bordered = [t for t in document.tables
                if t._tbl.tblPr.find(qn('w:tblBorders')) is not None
                and t._tbl.tblPr.find(qn('w:tblBorders')).find(qn('w:top')).get(qn('w:val')) == 'single']
    assert bordered


def test_mixed_pdf_ocr(monkeypatch, tmp_path):
    import extraction.pipeline as pipeline
    monkeypatch.setattr(pipeline, 'save_vendor_file', lambda *a: str(tmp_path/'source.pdf'))
    monkeypatch.setattr(pipeline, 'extract_pdf_content', lambda *a: {
        'pages_text': {1: 'Readable direct text ' * 10, 2: ''}, 'pages_tables': {}, 'total_pages': 2})
    monkeypatch.setattr(pipeline, 'perform_ocr_on_file', lambda *a: {'success': True, 'text': 'Scanned source 130 KLD', 'confidence': .8})
    import pypdfium2 as pdfium
    from unittest.mock import MagicMock
    fake = MagicMock(); fake.__getitem__.return_value.render.return_value.to_pil.return_value.save.side_effect = lambda b, **kw: b.write(b'image')
    monkeypatch.setattr(pdfium, 'PdfDocument', lambda *a: fake)
    result = pipeline.run_extraction_pipeline('mixed.pdf', b'%PDF-1.4\nfixture')
    assert result['success'] and result['extraction_method'] == 'hybrid_pdf'
    assert 'Scanned source 130 KLD' in result['source_text']


def test_image_proportions_and_missing_asset(tmp_path):
    from PIL import Image
    from documents.images import insert_plant_image
    path = tmp_path/'plant.png'
    Image.new('RGB', (800, 200), 'blue').save(path)
    doc = Document()
    insert_plant_image(doc, str(path))
    shape = doc.inline_shapes[0]
    assert abs(shape.width / shape.height - 4) < .001
    insert_plant_image(doc, str(tmp_path/'missing.png'))
    assert len(doc.inline_shapes) == 1


def test_ai_invalid_review(monkeypatch):
    import ai.quotation_analysis as module
    class Client:
        is_available = True
        def chat_completion(self, *args, **kwargs): return True, 'not JSON', None
    monkeypatch.setattr(module, 'default_ai_client', Client())
    assert not module.analyze_quotation_content({'snapshot': {}, 'items': []})['success']
