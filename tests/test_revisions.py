import importlib
import pytest

from models.user import User


@pytest.fixture()
def setup_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'rev_test.db'}")
    import config.settings as s
    importlib.reload(s)
    import database.connection as c
    importlib.reload(c)
    c.init_schema()
    import database.repositories.users as ur
    importlib.reload(ur)
    import services.quotations as sq
    importlib.reload(sq)

    user_id = ur.create(employee_id="T1", email="t1@x.com", full_name="Tester", role="admin")
    user = ur.get_by_id(user_id)
    return sq, user


def test_revision_and_duplication_flow(setup_db):
    sq, user = setup_db

    # 1. Create Quotation (Rev 0)
    q, rev0 = sq.create_new_quotation(
        user,
        quotation_format="plant_equipment",
        city="mumbai",
        initial_snapshot={"pricing": {"rate": "100000"}},
    )
    assert rev0.revision_number == 0

    items_rev0 = [
        {"item_type": "pricing", "item_name": "RO Skid", "quantity": 1, "rate": "500000.00", "tax_percent": "18"}
    ]
    sq.save_quotation_draft(user, q.id, rev0.id, snapshot_data={"price": 500000}, items=items_rev0)

    # 2. Create Revision 1
    updated_q, rev1 = sq.create_new_revision(user, q.id)
    assert rev1.revision_number == 2
    assert updated_q.current_revision_number == 2

    # Modify Revision 1 price
    items_rev1 = [
        {"item_type": "pricing", "item_name": "RO Skid", "quantity": 1, "rate": "600000.00", "tax_percent": "18"}
    ]
    sq.save_quotation_draft(user, q.id, rev1.id, snapshot_data={"price": 600000}, items=items_rev1)

    # 3. Verify Rev 0 remains unchanged
    bundle_r0 = sq.get_quotation_bundle(q.id, revision_number=1, actor=user)
    items_r0_loaded = bundle_r0["items"]
    assert items_r0_loaded[0].rate == "500000.00"

    # Verify Rev 1 has new value
    bundle_r1 = sq.get_quotation_bundle(q.id, revision_number=3, actor=user)
    items_r1_loaded = bundle_r1["items"]
    assert items_r1_loaded[0].rate == "600000.00"

    # 4. Duplicate Quotation
    dup_q, dup_rev0 = sq.duplicate_quotation(user, q.id)
    assert dup_q.quotation_number != q.quotation_number
    assert dup_q.status == "Draft"
    assert dup_rev0.revision_number == 0


def test_conflict_preserves_snapshot_and_isolation(setup_db):
    sq, user = setup_db
    q, rev = sq.create_new_quotation(user, quotation_format="miscellaneous", city="mumbai")
    assert sq.save_quotation_draft(user, q.id, rev.id, snapshot_data={"subject": "A"}, items=[], expected_version=q.version)
    assert not sq.save_quotation_draft(user, q.id, rev.id, snapshot_data={"subject": "B"}, items=[], expected_version=q.version)
    assert sq.get_quotation_bundle(q.id, actor=user)["snapshot"]["subject"] == "A"
    assert sq.get_quotation_bundle(q.id, 0, actor=user)["snapshot"].get("subject") == ""
    from database.repositories import users
    other = users.get_by_id(users.create(employee_id="other", email="other@example.test", full_name="Other", role="employee"))
    with pytest.raises(PermissionError):
        sq.get_quotation_bundle(q.id, actor=other)
    with pytest.raises(PermissionError):
        sq.save_quotation_draft(other, q.id, rev.id, snapshot_data={}, items=[])


def test_asset_snapshots_and_persisted_pdf_revision(setup_db, tmp_path, monkeypatch):
    sq, user = setup_db
    from docx import Document
    source = tmp_path/'synthetic-letterhead.docx'
    Document().save(source)
    import documents.template_resolver as resolver
    original = resolver.resolve_city_template
    monkeypatch.setattr(resolver, 'resolve_city_template', lambda city: {**original(city), 'template_path': str(source)})
    q, rev = sq.create_new_quotation(user, quotation_format='commercial' , city='mumbai', initial_snapshot={'plant_system_name':'Synthetic system','quoted_amount':'10','date':'2026-10-06','customer':{'company_name':'Demo','address':'Demo address','site_location':'Demo site','contact_person':'Demo contact'},'signatory':{'name':'Demo signatory','email':'demo@example.test'}})
    pinned = rev.get_snapshot()['asset_versions']
    assert len(pinned['template_path_sha256']) == 64
    assert 'asset_versions' in pinned['template_path']
    import documents.pdf_export as pdf
    monkeypatch.setattr(pdf, 'LIBREOFFICE_PATH', '/bin/sh')
    def convert(source, target):
        from pathlib import Path
        p = Path(target)/'fixture.pdf'; p.write_bytes(b'%PDF-1.4\nsynthetic fixture'); return str(p)
    monkeypatch.setattr(pdf, 'convert_docx_to_pdf_libreoffice', convert)
    result = pdf.export_quotation_pdf(user, q.id, 0)
    assert result['success']
    from database.repositories import generated_documents
    record = generated_documents.get_by_id(result['document_id'])
    assert record['revision_id'] == rev.id
    from pathlib import Path
    assert Path(record['file_path']).read_bytes() == result['bytes']
