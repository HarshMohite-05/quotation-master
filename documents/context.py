from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional

from config.settings import agreement_terms, company
from documents.template_resolver import resolve_city_template
from models.quotation import Quotation
from models.revision import QuotationRevision
from services.calculations import calculate_quotation_totals, format_inr


def format_indian_date(dt: Optional[datetime | date | str] = None) -> str:
    """Formats date in standard Indian business format: '06 October 2026'."""
    if dt is None:
        return date.today().strftime("%d/%m/%Y")
    if isinstance(dt, str):
        try:
            parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
            return parsed.strftime("%d/%m/%Y")
        except Exception:
            return dt
    return dt.strftime("%d/%m/%Y")


@dataclass
class DocumentContext:
    # Metadata
    quotation_number: str
    revision_number: int
    quotation_date: str
    quotation_format: str
    city_key: str
    city_label: str
    subject: str

    # Company
    company_name: str
    company_short_name: str
    company_tagline: str
    company_gstin: str
    company_cin: str
    company_pan: str
    company_website: str
    office_address: str
    office_phone: str
    office_email: str

    # Customer
    customer: dict[str, Any]

    # Sections Data
    technical: dict[str, Any] = field(default_factory=dict)
    equipment: list[dict[str, Any]] = field(default_factory=list)
    scope: dict[str, Any] = field(default_factory=dict)
    pricing_items: list[dict[str, Any]] = field(default_factory=list)
    financials: dict[str, Any] = field(default_factory=dict)
    commercial_terms: list[dict[str, Any]] = field(default_factory=list)
    agreement_terms: list[dict[str, Any]] = field(default_factory=list)
    custom_sections: list[dict[str, Any]] = field(default_factory=list)

    introduction: str = ""

    # Assets
    plant_image: Optional[dict[str, Any]] = None
    seal_path: Optional[str] = None
    signatory: dict[str, Any] = field(default_factory=dict)
    template_path: Optional[str] = None
    manual_commercial: dict[str, Any] = field(default_factory=dict)
    manual_miscellaneous: dict[str, Any] = field(default_factory=dict)
    plant_data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_quotation_and_revision(
        cls,
        quotation: Quotation,
        revision: QuotationRevision,
        items: list[Any],
        customer_record: Optional[Any] = None,
        snapshot_override: Optional[dict[str, Any]] = None,
    ) -> DocumentContext:
        """Constructs the authoritative single document context from persisted database records or draft snapshot."""
        snapshot = snapshot_override if snapshot_override is not None else revision.get_snapshot()
        if quotation.quotation_format == "commercial":
            from services.commercial import normalize_commercial
            snapshot = normalize_commercial(snapshot)
        city_res = snapshot.get("asset_versions") or resolve_city_template(quotation.city)
        comp = snapshot.get("company_version") or company()

        # Build customer dictionary (prefer revision snapshot for historical consistency)
        cust_snap = snapshot.get("customer", {})
        if not cust_snap and customer_record:
            cust_snap = {
                "id": customer_record.id,
                "company_name": customer_record.company_name,
                "contact_person": customer_record.contact_person,
                "email": customer_record.email,
                "phone": customer_record.phone,
                "address": customer_record.address,
                "city": customer_record.city,
                "state": customer_record.state,
                "pincode": customer_record.pincode,
                "gstin": customer_record.gstin,
            }

        # Date formatting
        q_date = format_indian_date(snapshot.get("date") or revision.created_at)

        # Separate items into equipment and pricing
        eq_list = []
        pr_list = []
        for item in items:
            d = item.to_dict() if hasattr(item, "to_dict") else dict(item)
            if d.get("item_type") == "equipment":
                eq_list.append(d)
            elif d.get("item_type") == "pricing" or "rate" in d:
                pr_list.append(d)

        # Fallback to snapshot lists if items table empty
        if not eq_list and "equipment" in snapshot:
            eq_list = snapshot["equipment"]
        if not pr_list and "pricing_items" in snapshot:
            pr_list = snapshot["pricing_items"]

        if quotation.quotation_format == "commercial":
            pr_list = snapshot["pricing_items"]

        if quotation.quotation_format == "plant_equipment":
            eq_list = snapshot.get("equipment", eq_list)
            pr_list = snapshot.get("pricing_items", pr_list)

        # Calculate Financials
        ov_disc = snapshot.get("pricing", {}).get("overall_discount", 0)
        add_chg = snapshot.get("pricing", {}).get("additional_charges", 0)
        financials = calculate_quotation_totals(pr_list, ov_disc, add_chg)

        if quotation.quotation_format == "commercial":
            from services.commercial import quoted_amount
            amount = quoted_amount(snapshot["quoted_amount"])
            financials.update(grand_total=amount, round_off=0, formatted_grand_total=format_inr(amount))

        # Commercial and Agreement Terms
        c_terms = snapshot.get("commercial_terms") if "commercial_terms" in snapshot else snapshot.get("terms", [])
        if snapshot.get("add_commercial_terms") is False:
            c_terms = []
        a_terms = snapshot.get("agreement_terms", [])
        if snapshot.get("add_agreement_terms") is False:
            a_terms = []

        # Plant Image
        plant_img = snapshot.get("plant_image")
        if not plant_img and revision.plant_image_path:
            plant_img = {"path": revision.plant_image_path}

        # Signatory
        sig = snapshot.get("signatory", {})
        if not sig.get("name") and revision.signatory_name:
            sig["name"] = revision.signatory_name
            sig["designation"] = revision.signatory_designation or "Authorized Signatory"

        return cls(
            quotation_number=snapshot.get("quotation_number", quotation.quotation_number),
            revision_number=revision.revision_number,
            quotation_date=q_date,
            quotation_format=quotation.quotation_format,
            city_key=quotation.city.lower(),
            city_label=city_res.get("label", quotation.city.title()),
            introduction=snapshot.get("introduction", ""),
            subject=snapshot.get("subject") or quotation.subject or "Quotation for Industrial Water Treatment Solution",
            company_name=comp.get("name", "Nirmaan WaterTech Solutions Pvt. Ltd."),
            company_short_name=comp.get("short_name", "Nirmaan WaterTech"),
            company_tagline=comp.get("tagline", "Advanced Water & Wastewater Treatment Solutions"),
            company_gstin=city_res.get("gstin") or comp.get("gstin", ""),
            company_cin=comp.get("cin", ""),
            company_pan=comp.get("pan", ""),
            company_website=comp.get("website", "www.nirmaanwatertech.com"),
            office_address=city_res.get("office_address", ""),
            office_phone=city_res.get("phone", ""),
            office_email=city_res.get("email", ""),
            customer=cust_snap,
            technical=snapshot.get("technical", {}),
            equipment=eq_list,
            scope=snapshot.get("scope", {}),
            pricing_items=pr_list,
            financials=financials,
            commercial_terms=c_terms,
            agreement_terms=a_terms,
            custom_sections=snapshot.get("custom_sections", []),
            plant_image=plant_img,
            seal_path=city_res.get("seal_path"),
            signatory=sig,
            template_path=city_res.get("template_path"),
            manual_commercial=snapshot.get("manual_commercial", {}),
            manual_miscellaneous=snapshot.get("manual_miscellaneous", {}),
            plant_data=snapshot if quotation.quotation_format == "plant_equipment" else {},
        )
