"""Populate demonstration customers and sample quotations for all 3 formats.

Usage:  python scripts/load_demo_data.py
"""
import json
import sys
from pathlib import Path

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from database.connection import init_schema
from database.repositories import customers as customers_repo, users as users_repo
from quotation_formats.commercial import CommercialFormat
from quotation_formats.miscellaneous import MiscellaneousFormat
from quotation_formats.plant_equipment import PlantEquipmentFormat
from services.quotations import create_new_quotation, save_quotation_draft


def main() -> int:
    init_schema()

    # Find admin or first user
    users = users_repo.list_all()
    if not users:
        print("Please run scripts/initialize_database.py first.")
        return 1
    actor = users[0]

    demo_dir = BASE_DIR / "data" / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    # 1. Demo Customers
    demo_customers = [
        {
            "company_name": "Apex Pharmaceuticals Ltd",
            "contact_person": "Dr. Alok Verma",
            "email": "purchase@apexpharma.com",
            "phone": "+91 98200 12345",
            "address": "Plot 45, MIDC Industrial Area, Andheri East",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pincode": "400093",
            "gstin": "27AABCA1111A1Z1",
            "notes": "High purity purified water system requirement",
        },
        {
            "company_name": "Gujarat DyeChem Industries",
            "contact_person": "Suresh Patel",
            "email": "spatel@dyechem.in",
            "phone": "+91 98980 12345",
            "address": "Block 12, GIDC Chemical Zone, Vatva",
            "city": "Ahmedabad",
            "state": "Gujarat",
            "pincode": "382445",
            "gstin": "24AABCD2222B1Z2",
            "notes": "Effluent treatment and ZLD recycling",
        },
        {
            "company_name": "Zenith Beverage Bottlers",
            "contact_person": "Manish Mehta",
            "email": "mmehta@zenithbev.com",
            "phone": "+91 98110 54321",
            "address": "Gat No. 120, Chakan Industrial Area",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "410501",
            "gstin": "27AABCZ3333C1Z3",
            "notes": "Packaged drinking water RO system",
        },
    ]

    with open(demo_dir / "customers.json", "w", encoding="utf-8") as f:
        json.dump(demo_customers, f, indent=2)

    created_cust_ids = []
    for c in demo_customers:
        existing = customers_repo.list_all(c["company_name"])
        if existing:
            created_cust_ids.append(existing[0].id)
        else:
            cid = customers_repo.create(
                company_name=c["company_name"],
                contact_person=c["contact_person"],
                email=c["email"],
                phone=c["phone"],
                address=c["address"],
                city=c["city"],
                state=c["state"],
                pincode=c["pincode"],
                gstin=c["gstin"],
                notes=c["notes"],
                created_by=actor.id,
            )
            created_cust_ids.append(cid)
    print(f"Demo customers seeded: {len(created_cust_ids)}")

    # 2. Quotation Format 1: Plant & Equipment (Mumbai)
    pe_snap = PlantEquipmentFormat.default_snapshot()
    pe_equip = PlantEquipmentFormat.default_equipment()
    pe_pricing = PlantEquipmentFormat.default_pricing()
    pe_items = pe_equip + pe_pricing
    with open(demo_dir / "plant_equipment.json", "w", encoding="utf-8") as f:
        json.dump({"snapshot": pe_snap, "items": pe_items}, f, indent=2)

    q1, rev1 = create_new_quotation(
        actor,
        quotation_format="plant_equipment",
        city="mumbai",
        customer_id=created_cust_ids[0],
        subject="Quotation for 5000 LPH Skid-Mounted RO Plant",
        initial_snapshot=pe_snap,
    )
    save_quotation_draft(actor, q1.id, rev1.id, snapshot_data=pe_snap, items=pe_items, status="Generated")
    print(f"Created Plant & Equipment quotation: {q1.quotation_number}")

    # 3. Quotation Format 2: Miscellaneous (Ahmedabad)
    misc_snap = MiscellaneousFormat.default_snapshot()
    misc_items = MiscellaneousFormat.default_items()
    with open(demo_dir / "miscellaneous.json", "w", encoding="utf-8") as f:
        json.dump({"snapshot": misc_snap, "items": misc_items}, f, indent=2)

    q2, rev2 = create_new_quotation(
        actor,
        quotation_format="miscellaneous",
        city="ahmedabad",
        customer_id=created_cust_ids[1],
        subject="Quotation for Antiscalant Chemicals and Softener Resins",
        initial_snapshot=misc_snap,
    )
    save_quotation_draft(actor, q2.id, rev2.id, snapshot_data=misc_snap, items=misc_items, status="Approved")
    print(f"Created Miscellaneous quotation: {q2.quotation_number}")

    # 4. Quotation Format 3: Commercial (Mumbai)
    comm_snap = CommercialFormat.default_snapshot()
    comm_items = CommercialFormat.default_items()
    with open(demo_dir / "commercial.json", "w", encoding="utf-8") as f:
        json.dump({"snapshot": comm_snap, "items": comm_items}, f, indent=2)

    q3, rev3 = create_new_quotation(
        actor,
        quotation_format="commercial",
        city="mumbai",
        customer_id=created_cust_ids[2],
        subject="Commercial Turnkey Proposal for Water Purification Facility",
        initial_snapshot=comm_snap,
    )
    save_quotation_draft(actor, q3.id, rev3.id, snapshot_data=comm_snap, items=comm_items, status="Draft")
    print(f"Created Commercial quotation: {q3.quotation_number}")

    print("\nAll demo data loaded successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
