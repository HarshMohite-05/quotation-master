"""Template-derived Plant cover renderer; no changes to shared document helpers."""
from copy import deepcopy
from pathlib import Path
import re
from docx import Document
from docx.text.paragraph import Paragraph
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.shared import Inches, Pt
from docx.oxml.ns import qn
from services.pe_cover import reference
from services.text_formatting import format_volume_units

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/plant_equipment/quotation_format.docx"


def _fill(p, text):
    prototype = next((deepcopy(r._r.rPr) for r in p.runs if r._r.rPr is not None), None)
    for child in list(p._p):
        if child.tag != qn("w:pPr"): p._p.remove(child)
    run = p.add_run(text)
    if prototype is not None: run._r.insert(0, prototype)
    return run


def cover_document(data, template_path=None):
    # Keep cover body formatting from the quotation reference, but use the
    # selected office's document for section geometry and header/footer assets.
    reference_doc = Document(TEMPLATE)
    prototypes = {i: deepcopy(reference_doc.paragraphs[i]._p) for i in [1,3,4,5,6,7,8,9,11,12,13,14,15]}
    template_path = template_path or (data.get('asset_versions') or {}).get('template_path')
    if not template_path and data.get('city'):
        from documents.template_resolver import resolve_city_template
        template_path = resolve_city_template(data['city'])['template_path']
    source_template = Path(template_path) if template_path else TEMPLATE
    doc = Document(source_template)
    for child in list(doc.element.body):
        if child.tag != qn("w:sectPr"): doc.element.body.remove(child)
    customer = data.get("customer", {})
    subject = format_volume_units(data.get("subject", ""))
    site = customer.get("site_location", "").strip()

    def add(index, text):
        node = deepcopy(prototypes[index]); doc.element.body.insert(len(doc.element.body)-1,node)
        p = Paragraph(node,doc._body)
        if text is not None: _fill(p,text)
        # Source carries tab-only and instruction indent artefacts; no typed spaces.
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Pt(0)
        p.paragraph_format.right_indent = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        return p

    p = add(1, "")
    p.paragraph_format.tab_stops.clear_all()
    section = doc.sections[0]
    p.paragraph_format.tab_stops.add_tab_stop(section.page_width-section.left_margin-section.right_margin, WD_TAB_ALIGNMENT.RIGHT)
    day = __import__('datetime').date.fromisoformat(data['date'][:10])
    _fill(p, reference(data) + '\tDate: ' + day.strftime('%d/%m/%Y'))
    p.paragraph_format.space_after = Pt(14)
    add(3, 'To,')
    add(4, customer.get('company_name','').rstrip(' ,') + (',' if customer.get('company_name') else ''))
    for line in customer.get('address','').splitlines():
        if line.strip():add(5,line.strip())
    if site: add(6,'Site: ' + site)
    add(7,'')
    if customer.get('contact_person'): add(8,"Kind Attn'.: " + customer['contact_person'])
    if customer.get('contact_person'):add(9,'')
    add(11,'Subject: Quotation for ' + subject)
    add(12,'')
    add(13,data.get('pe_greeting','Dear Sir,'))
    add(14,'')
    passage = data.get('introduction','')
    passage_paragraphs = []
    for text in re.split(r'\n\s*\n',passage.strip()):
        text = format_volume_units(text)
        p=add(15,text);p.alignment=WD_ALIGN_PARAGRAPH.LEFT
        passage_paragraphs.append(p)
        p.paragraph_format.left_indent=Pt(0)
        p.paragraph_format.right_indent=Pt(0)
        p.paragraph_format.space_after=Pt(12)
        for run in p.runs:
            run.bold = False
        if subject and data.get('pe_passage_mode', 'Standard passage') == 'Standard passage' and subject in text:
            p.clear()
            parts = text.split(subject)
            for index, part in enumerate(parts):
                p.add_run(part).bold = False
                if index < len(parts) - 1:
                    p.add_run(subject).bold = True
    if data.get('add_image'):
        path=(data.get('plant_image') or {}).get('path')
        if path and Path(path).is_file():
            if passage_paragraphs:
                passage_paragraphs[-1].paragraph_format.space_after = Pt(0)
            # Three explicit body lines also remain visible in the live preview.
            for _ in range(3):
                gap = add(14, '')
                gap.paragraph_format.space_after = Pt(0)
                gap.paragraph_format.line_spacing = Pt(12)
                gap.runs[0].font.size = Pt(12)
            from PIL import Image
            with Image.open(path) as image:w,h=image.size
            usable_width = (section.page_width-section.left_margin-section.right_margin) / 914400
            factor=min(usable_width/w,3.2/h)
            p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.right_indent = Pt(0)
            p.add_run().add_picture(path,width=Inches(w*factor),height=Inches(h*factor))
    from documents.pe_formatting import format_paragraph
    for p in doc.paragraphs:
        if p._p.xpath(".//w:drawing"):continue
        format_paragraph(p, "subject" if p.text.startswith("Subject:") else "body")
        if not p.text.strip():
            p.paragraph_format.line_spacing = Pt(12)
    return _TemplateDocument(doc, source_template)


def generate_cover_bytes(data, validate=True):
    from services.pe_cover import cover_errors
    if validate and (errors := cover_errors(data)):
        raise ValueError('; '.join(errors.values()))
    import io
    buffer=io.BytesIO();cover_document(data).save(buffer)
    return buffer.getvalue()


class _TemplateDocument:
    """Preserve template furniture bytes when python-docx serializes the edited body."""
    def __init__(self, document, source_template=TEMPLATE):
        self._document = document
        self._source_template = source_template

    def __getattr__(self, name):
        return getattr(self._document, name)

    def save(self, target):
        import io
        from zipfile import ZipFile, ZIP_DEFLATED
        buffer=io.BytesIO()
        self._document.save(buffer)
        result=io.BytesIO()
        with ZipFile(self._source_template) as source, ZipFile(buffer) as generated, ZipFile(result,'w',ZIP_DEFLATED) as output:
            for info in generated.infolist():
                name=info.filename
                preserve = name.startswith(('word/header','word/footer','word/styles','word/numbering','word/media')) or name.startswith(('word/_rels/header','word/_rels/footer'))
                content=source.read(name) if preserve and name in source.namelist() else generated.read(name)
                output.writestr(info,content)
        if hasattr(target,'write'):target.write(result.getvalue())
        else:Path(target).write_bytes(result.getvalue())
