import pytest
from sqlalchemy import select, func
from tests.test_revisions import setup_db
from database.connection import transaction
from database import tables as t
from database.repositories import quotations as repo, users


def create(sq, user):
    return sq.create_new_quotation(user, quotation_format="plant_equipment", city="mumbai", initial_snapshot={})


def test_delete_children_and_keep_other_quotation(setup_db):
    sq, user = setup_db
    q, rev = create(sq, user)
    other, _ = create(sq, user)
    with transaction() as conn:
        conn.execute(t.quotation_items.insert().values(revision_id=rev.id, item_name="Pump"))
        conn.execute(t.reviews.insert().values(quotation_id=q.id, revision_id=rev.id, status="approved"))
        conn.execute(t.generated_documents.insert().values(quotation_id=q.id, revision_id=rev.id, doc_type="docx", file_name="test.docx", file_path="test.docx"))
    sq.delete_quotation(user, q.id, expected_version=q.version)
    assert repo.get_by_id(q.id) is None
    assert repo.get_by_id(other.id) is not None
    with transaction() as conn:
        for table in [t.quotation_items, t.reviews, t.generated_documents]:
            assert conn.scalar(select(func.count()).select_from(table)) == 0
        assert conn.scalar(select(func.count()).select_from(t.quotation_revisions)) == 1
        assert conn.scalar(select(func.count()).select_from(t.number_reservations)) == 2
        assert conn.scalar(select(func.count()).select_from(t.audit_log).where(t.audit_log.c.action == "quotation.delete")) == 1


def test_stale_delete_and_unauthorized_delete_preserve_data(setup_db):
    sq, user = setup_db
    q, rev = create(sq, user)
    uid = users.create(employee_id="OTHER", email="other@example.test", full_name="Other", role="employee")
    with pytest.raises(PermissionError):
        sq.delete_quotation(users.get_by_id(uid), q.id, expected_version=q.version)
    with pytest.raises(ValueError, match="changed"):
        sq.delete_quotation(user, q.id, expected_version=q.version + 1)
    assert repo.get_by_id(q.id) is not None


def test_history_delete_confirmation_and_cancel(setup_db):
    from streamlit.testing.v1 import AppTest
    sq, user = setup_db
    q, _ = create(sq, user)
    app = AppTest.from_string(f'''
from database.repositories.users import get_by_id
from ui.screens.quotation_history import render
render(get_by_id({user.id}))
''').run()
    assert not app.exception
    app.button(key=f"hist_delete_{q.id}").click().run()
    assert repo.get_by_id(q.id) is not None
    app.button(key=f"hist_delete_cancel_{q.id}").click().run()
    assert repo.get_by_id(q.id) is not None
    app.button(key=f"hist_delete_{q.id}").click().run()
    app.button(key=f"hist_delete_confirm_{q.id}").click().run()
    assert not app.exception
    assert repo.get_by_id(q.id) is None
    assert any("Deleted" in message.value for message in app.success)
