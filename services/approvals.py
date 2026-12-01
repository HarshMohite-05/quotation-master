from sqlalchemy import insert
from database.connection import transaction
from database.tables import reviews
from database.repositories import quotations, revisions
from services.permissions import require, require_quotation


def review_revision(actor, quotation_id, revision_id, status, comments=''):
    require(actor, 'quotation.approve')
    q = quotations.get_by_id(quotation_id)
    if not q: raise ValueError('Quotation not found')
    require_quotation(actor, q)
    rev = revisions.get_by_id(revision_id)
    if not rev or rev.quotation_id != q.id: raise ValueError('Revision mismatch')
    if status not in {'approved', 'rejected', 'revision_requested'}: raise ValueError('Invalid status')
    with transaction() as conn:
        conn.execute(insert(reviews).values(quotation_id=q.id, revision_id=rev.id,
            reviewer_id=actor.id, status=status, comments=comments))
    quotations.update_status(q.id, 'Approved' if status == 'approved' else 'Under Review', updated_by=actor.id)
