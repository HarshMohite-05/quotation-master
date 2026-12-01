"""Plant-only draft persistence with manual reference and dedicated input storage."""
import copy
import json
from datetime import datetime, timezone
from sqlalchemy import insert, select, update
from database.connection import transaction, get_engine
from database.tables import quotations, quotation_revisions, quotation_items, audit_log
from database.pe_tables import metadata, pe_quotations
from database.repositories import quotations as qrepo, revisions as rrepo
from services.permissions import require_quotation
from services.plant_review import sync
from services.calculations import calculate_quotation_totals
from services.asset_versions import freeze_assets
from services.pe_cover import reference


def save_quotation_draft(actor, quotation_id, revision_id, *, snapshot_data, items, expected_version=None, status=None):
    quotation = qrepo.get_by_id(quotation_id)
    if not quotation or quotation.quotation_format != "plant_equipment":
        raise ValueError("Plant & Equipment quotation required.")
    require_quotation(actor, quotation, edit=True)
    revision = rrepo.get_by_id(revision_id)
    if not revision or revision.quotation_id != quotation_id:
        raise ValueError("Revision does not belong to quotation.")
    snapshot = copy.deepcopy(snapshot_data)
    snapshot["equipment"] = [copy.deepcopy(it) for it in items if it.get("item_type") == "equipment"]
    snapshot["pricing_items"] = [copy.deepcopy(it) for it in items if it.get("item_type") == "pricing"]
    sync(snapshot, actor.id, quotation.current_revision_number+1, revision.get_snapshot())
    totals = calculate_quotation_totals(snapshot["pricing_items"], snapshot.get("pricing",{}).get("overall_discount",0), snapshot.get("pricing",{}).get("additional_charges",0))
    snapshot["calculations"] = {k: str(v) for k,v in totals.items()}
    snapshot["last_saved_at"] = datetime.now(timezone.utc).isoformat()
    snapshot["revision_number"] = quotation.current_revision_number+1
    snapshot["quotation_format"] = "plant_equipment"
    requested = reference(snapshot) if snapshot.get("pe_quote_no", "").strip() else quotation.quotation_number
    snapshot["quotation_number"] = requested
    freeze_assets(quotation.city,snapshot)
    metadata.create_all(get_engine())
    with transaction() as conn:
        if conn.engine.name == "sqlite": conn.exec_driver_sql("BEGIN IMMEDIATE")
        changed = conn.execute(update(quotations).where(quotations.c.id==quotation_id,
            quotations.c.version==(expected_version if expected_version is not None else quotation.version)
        ).values(version=quotations.c.version+1, current_revision_number=snapshot["revision_number"],
                 updated_by=actor.id, status=status or "Draft", subject=snapshot.get("subject","")))
        if changed.rowcount != 1:return False
        if requested != quotation.quotation_number:
            if conn.execute(select(quotations.c.id).where(quotations.c.quotation_number==requested,quotations.c.id!=quotation_id)).first():
                raise ValueError("This quotation number is already assigned to another quotation.")
            # Existing reservations prevent reuse of issued numbers, including deleted quotations.
            from database.tables import number_reservations
            if conn.execute(select(number_reservations.c.id).where(number_reservations.c.quotation_number==requested)).first():
                raise ValueError("This quotation number is already reserved. Choose another number.")
            from services.numbering import get_city_code
            from services.pe_cover import financial_year
            conn.execute(insert(number_reservations).values(financial_year=financial_year(snapshot['date']),
                city_code=get_city_code(quotation.city), prefix="NWTS", sequence_number=int(snapshot['pe_quote_no']) if snapshot['pe_quote_no'].isdigit() else 0,
                quotation_number=requested, reserved_by=actor.id))
            conn.execute(update(quotations).where(quotations.c.id==quotation_id).values(quotation_number=requested))
        rid=conn.execute(insert(quotation_revisions).values(quotation_id=quotation_id,revision_number=snapshot['revision_number'],
            snapshot_data=json.dumps(snapshot),created_by=actor.id,subtotal=str(totals['subtotal']),
            tax_amount=str(totals['tax_amount']),total_amount=str(totals['grand_total']))).inserted_primary_key[0]
        columns=set(quotation_items.c.keys())-{'id','revision_id','sort_order'}
        for i,item in enumerate(items):
            values={k:str(v) if k in {'quantity','rate','amount','discount_percent','tax_percent'} else v for k,v in item.items() if k in columns}
            conn.execute(insert(quotation_items).values(**values,revision_id=rid,sort_order=i))
        values=dict(revision_id=rid,inputs_json=json.dumps(snapshot))
        if conn.execute(select(pe_quotations.c.quotation_id).where(pe_quotations.c.quotation_id==quotation_id)).first():
            conn.execute(update(pe_quotations).where(pe_quotations.c.quotation_id==quotation_id).values(**values))
        else:conn.execute(insert(pe_quotations).values(quotation_id=quotation_id,**values))
        conn.execute(insert(audit_log).values(user_id=actor.id,action="draft_saved",entity="quotation",entity_id=str(quotation_id),details=json.dumps({'revision_id':rid})))
    return True
