from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import streamlit as st

from config.settings import BASE_DIR
from documents.context import DocumentContext
from services.calculations import format_inr


def _image_to_base64(path_str: str) -> str:
    try:
        p = Path(path_str)
        if not p.is_absolute():
            p = BASE_DIR / path_str
        if p.exists():
            data = p.read_bytes()
            ext = p.suffix.lstrip(".").lower()
            mime = f"image/{'jpeg' if ext in ('jpg', 'jpeg') else ext}"
            return f"data:{mime};base64,{base64.b64encode(data).decode()}"
    except Exception:
        pass
    return ""


def render_document_preview(context: DocumentContext) -> None:
    """Renders a pixel-perfect preview of the quotation document identical to generated DOCX/PDF."""
    if context.quotation_format == 'commercial' and context.manual_commercial:
        from ui.manual_commercial import preview
        from datetime import date
        payload = dict(context.manual_commercial)
        payload['date'] = date.fromisoformat(payload['date'])
        return preview(payload, template_path=context.template_path, seal_path=context.seal_path)
    if context.quotation_format == "commercial":
        return render_commercial_content_preview(context)
    cust = context.customer
    tech = context.technical
    fin = context.financials
    scope = context.scope

def _inject_preview_css() -> None:
    st.markdown(
        """
        <style>
        .doc-preview-sheet {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
            border-radius: 4px;
            padding: 35px 45px;
            color: #1E293B;
            font-family: 'Calibri', 'Inter', sans-serif;
            margin-bottom: 25px;
        }
        .doc-brand-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            border-bottom: 2px solid #004B87;
            padding-bottom: 12px;
            margin-bottom: 20px;
        }
        .doc-brand-title {
            color: #004B87;
            font-size: 20px;
            font-weight: 700;
            margin: 0;
        }
        .doc-brand-sub {
            color: #64748B;
            font-size: 11px;
            margin: 2px 0 0 0;
        }
        .doc-meta-box {
            display: flex;
            justify-content: space-between;
            background: #F8FAFC;
            border-radius: 4px;
            padding: 8px 14px;
            margin-bottom: 16px;
            font-size: 13px;
        }
        .doc-table-header {
            background-color: #004B87;
            color: #FFFFFF;
            font-weight: 600;
            font-size: 12px;
        }
        .doc-section-h1 {
            color: #004B87;
            font-size: 14px;
            font-weight: 700;
            margin-top: 22px;
            margin-bottom: 8px;
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 4px;
        }
        .doc-section-h2 {
            color: #004B87;
            font-size: 13px;
            font-weight: 600;
            margin-top: 14px;
            margin-bottom: 4px;
        }
        .doc-total-box {
            background-color: #F1F5F9;
            font-weight: 700;
            color: #004B87;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_plant_first_page_preview(context: DocumentContext) -> None:
    """Renders the exact first-page quotation sheet matching 5.Quotation Format - Copy.docx."""
    import base64
    from html import escape
    import re
    from quotation_formats.plant_equipment_defaults import (
        build_fixed_introduction,
        normalize_subject_and_plant_name,
    )

    _inject_preview_css()
    cust = context.customer
    raw_subj = context.plant_data.get("plant_name") or context.plant_data.get("subject") or context.subject
    clean_plant, full_subj = normalize_subject_and_plant_name(raw_subj)
    intro_p = build_fixed_introduction(clean_plant)

    site_raw = (cust.get("site_location") or cust.get("site") or "").strip()
    clean_site = re.sub(r"^site\s*[:–-]\s*", "", site_raw, flags=re.IGNORECASE).strip()
    site_text = f"Site: {clean_site}" if clean_site else "Site:"

    attn_raw = (cust.get("contact_person") or cust.get("attention") or "").strip()
    clean_attn = re.sub(r"^(?:kind\s+attn[’']?\s*[:.]*)\s*", "", attn_raw, flags=re.IGNORECASE).strip()
    attn_text = f"Kind Attn’.: {clean_attn}" if clean_attn else "Kind Attn’.:"

    has_image = bool(context.plant_data.get("add_image")) and bool(context.plant_image and context.plant_image.get("path"))
    if context.plant_data.get("add_image") is None and not has_image:
        has_image = bool(context.plant_image and context.plant_image.get("path"))

    img_html = ""
    if has_image and context.plant_image and context.plant_image.get("path"):
        p_path = Path(context.plant_image["path"])
        if p_path.is_file():
            b64 = base64.b64encode(p_path.read_bytes()).decode("utf-8")
            mime = "image/png" if p_path.suffix.lower() == ".png" else "image/jpeg"
            img_html = f'<div style="text-align: center; margin-top: 14pt;"><img src="data:{mime};base64,{b64}" style="max-width: 80%; max-height: 350px; object-fit: contain;" /></div>'

    st.markdown(
        f"""
        <div class="doc-preview-sheet" style="font-family: 'Times New Roman', Times, serif;">
            <div class="doc-brand-header">
                <div>
                    <div class="doc-brand-title">{context.company_name}</div>
                    <div class="doc-brand-sub">{context.company_tagline}</div>
                    <div class="doc-brand-sub">CIN: {context.company_cin} | GSTIN: {context.company_gstin}</div>
                </div>
                <div style="text-align: right; font-size: 11px; color: #475569;">
                    <strong>{context.city_label} Office:</strong><br>
                    {context.office_address}<br>
                    Phone: {context.office_phone} | Email: {context.office_email}
                </div>
            </div>

            <div style="display: flex; justify-content: space-between; font-size: 12pt; font-weight: bold; margin-bottom: 12pt;">
                <div>{context.quotation_number}</div>
                <div>Date: {context.quotation_date}</div>
            </div>

            <div style="font-size: 12pt; line-height: 1.25; font-weight: bold; margin-bottom: 0;">
                <div>To,</div>
                {"<div>" + escape(cust.get('company_name', '')) + "</div>" if cust.get('company_name') else ""}
                {"<div>" + escape(cust.get('address', '')) + "</div>" if cust.get('address') else ""}
                {("<div>" + escape(site_text) + "</div>") if not cust.get('omit_site') else ""}
            </div>

            <div style="font-size: 12pt; font-weight: bold; margin-top: 24pt; margin-bottom: 12pt;">
                {escape(attn_text)}
            </div>

            <div style="text-align: center; font-size: 14pt; font-weight: bold; text-decoration: underline; color: #1A6CA8; margin: 12pt 0;">
                {escape(full_subj)}
            </div>

            <div style="font-size: 12pt; margin-bottom: 12pt;">
                Dear Sir,
            </div>

            <div style="font-size: 12pt; line-height: 1.0; margin-bottom: 12pt; text-align: left;">
                {escape(intro_p)}
            </div>

            {img_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_document_preview(context: DocumentContext) -> None:
    """Renders a pixel-perfect preview of the quotation document identical to generated DOCX/PDF."""
    if context.quotation_format == 'commercial' and context.manual_commercial:
        from ui.manual_commercial import preview
        from datetime import date
        payload = dict(context.manual_commercial)
        payload['date'] = date.fromisoformat(payload['date'])
        return preview(payload, template_path=context.template_path, seal_path=context.seal_path)
    if context.quotation_format == "commercial":
        return render_commercial_content_preview(context)
    cust = context.customer
    tech = context.technical
    fin = context.financials
    scope = context.scope

    _inject_preview_css()

    with st.container():
        if context.quotation_format == "plant_equipment":
            render_plant_first_page_preview(context)
            st.markdown(
                '<div style="page-break-after: always; border-bottom: 2px dashed #94A3B8; margin: 24px 0;"></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="doc-preview-sheet">
                    <div class="doc-brand-header">
                        <div>
                            <div class="doc-brand-title">{context.company_name}</div>
                            <div class="doc-brand-sub">{context.company_tagline}</div>
                            <div class="doc-brand-sub">CIN: {context.company_cin} | GSTIN: {context.company_gstin}</div>
                        </div>
                        <div style="text-align: right; font-size: 11px; color: #475569;">
                            <strong>{context.city_label} Office:</strong><br>
                            {context.office_address}<br>
                            Phone: {context.office_phone} | Email: {context.office_email}
                        </div>
                    </div>

                    <div class="doc-meta-box">
                        <div>
                            <strong style="color: #004B87;">REF NO:</strong> 
                            <span style="font-weight: 600;">{context.quotation_number} (Rev {context.revision_number})</span>
                        </div>
                        <div>
                            <strong style="color: #004B87;">DATE:</strong> {context.quotation_date}
                        </div>
                    </div>

                    <div style="margin-bottom: 16px; font-size: 13px; line-height: 1.4;">
                        <div style="font-weight: 700; color: #004B87; margin-bottom: 2px;">TO,</div>
                        <div style="font-weight: 700; font-size: 14px;">M/s {cust.get('company_name', 'Client')}</div>
                        {"<div>Kind Attn: " + cust.get('contact_person') + "</div>" if cust.get('contact_person') else ""}
                        {"<div>" + cust.get('address') + "</div>" if cust.get('address') else ""}
                        {"<div>" + cust.get('city', '') + (" - " + cust.get('pincode') if cust.get('pincode') else '') + "</div>" if cust.get('city') else ""}
                        {"<div>Phone: " + cust.get('phone') + "</div>" if cust.get('phone') else ""}
                        {"<div>Email: " + cust.get('email') + "</div>" if cust.get('email') else ""}
                        {"<div>GSTIN: " + cust.get('gstin') + "</div>" if cust.get('gstin') else ""}
                    </div>

                    <div style="font-size: 14px; margin-bottom: 14px;">
                        <strong style="color: #004B87;">SUB:</strong> 
                        <span style="text-decoration: underline; font-weight: 600;">{context.subject}</span>
                    </div>

                    <div style="font-size: 13px; margin-bottom: 16px; color: #334155;">
                        Dear Sir / Madam,<br>
                        We thank you for your valued enquiry. Nirmaan WaterTech Solutions Pvt. Ltd. is pleased to submit our detailed techno-commercial offer below for your review.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Technical & Plant Images
        if context.quotation_format == "plant_equipment":
            st.markdown('<div class="doc-section-h1">1. TECHNICAL SPECIFICATIONS & SYSTEM DESIGN</div>', unsafe_allow_html=True)
            p_name = tech.get("plant_name", "Water Treatment Plant")
            p_cap = tech.get("capacity", "")
            st.write(f"**Plant Type:** {p_name} | **Design Capacity:** {p_cap}")

            design_params = tech.get("design_parameters", {})
            if design_params:
                st.markdown('<div class="doc-section-h2">Design Parameters</div>', unsafe_allow_html=True)
                p_items = [{"Parameter": k.replace("_", " ").title(), "Specification": str(v)} for k, v in design_params.items() if v]
                if p_items:
                    st.table(p_items)

            if tech.get("process"):
                st.markdown('<div class="doc-section-h2">Process Description</div>', unsafe_allow_html=True)
                st.write(tech.get("process"))

            # Equipment Table
            if context.equipment:
                st.markdown('<div class="doc-section-h1">2. BILL OF QUANTITIES & EQUIPMENT</div>', unsafe_allow_html=True)
                eq_display = []
                for e in context.equipment:
                    eq_display.append({
                        "Sr.": e.get("sr_no", 1),
                        "Equipment": e.get("item_name", ""),
                        "Specification": e.get("description", ""),
                        "Make / Model": f"{e.get('make', '')} {e.get('model', '')}".strip(),
                        "Qty": f"{e.get('quantity', 1)} {e.get('unit', 'No')}",
                        "Remarks": e.get("remarks", ""),
                    })
                st.dataframe(eq_display, use_container_width=True, hide_index=True)

            # Scope Matrix
            if scope:
                st.markdown('<div class="doc-section-h1">3. SCOPE OF SUPPLY & BATTERY LIMITS</div>', unsafe_allow_html=True)
                if scope.get("scope_of_supply"):
                    st.markdown(f"**Scope of Supply:** {scope.get('scope_of_supply')}")
                if scope.get("inclusions"):
                    st.markdown(f"**Inclusions:** {scope.get('inclusions')}")
                if scope.get("exclusions"):
                    st.markdown(f"**Exclusions:** {scope.get('exclusions')}")
                if scope.get("customer_scope"):
                    st.markdown(f"**Customer Scope:** {scope.get('customer_scope')}")

        # Pricing Table
        sec_num = "4" if context.quotation_format == "plant_equipment" else "1"
        st.markdown(f'<div class="doc-section-h1">{sec_num}. COMMERCIAL OFFER & PRICING SCHEDULE</div>', unsafe_allow_html=True)
        calc_items = fin.get("items", context.pricing_items)
        if calc_items:
            pr_display = []
            for item in calc_items:
                pr_display.append({
                    "Sr.": item.get("sr_no", 1),
                    "Item Description": item.get("item_name", ""),
                    "Qty": f"{item.get('quantity', 1)} {item.get('unit', 'Nos')}",
                    "Rate (₹)": format_inr(item.get("rate", 0), include_symbol=False),
                    "Disc %": f"{item.get('discount_percent', 0)}%",
                    "GST %": f"{item.get('tax_percent', 18)}%",
                    "Amount (₹)": format_inr(item.get("taxable_amount", item.get("amount", 0)), include_symbol=False),
                })
            st.dataframe(pr_display, use_container_width=True, hide_index=True)

        # Financial Summary Card
        c1, c2 = st.columns([1.5, 1])
        with c2:
            st.markdown(
                f"""
                <div style="background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; padding: 14px; font-size: 13px;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
                        <span>Subtotal (Taxable):</span>
                        <strong>{format_inr(fin.get('taxable_amount', fin.get('subtotal', 0)))}</strong>
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
                        <span>GST / Taxes:</span>
                        <strong>{format_inr(fin.get('tax_amount', 0))}</strong>
                    </div>
                    {"<div style='display: flex; justify-content: space-between; margin-bottom: 4px;'><span>Additional Charges:</span><strong>" + format_inr(fin.get('additional_charges')) + "</strong></div>" if float(fin.get('additional_charges', 0)) > 0 else ""}
                    {"<div style='display: flex; justify-content: space-between; margin-bottom: 4px;'><span>Round Off:</span><strong>" + format_inr(fin.get('round_off')) + "</strong></div>" if float(fin.get('round_off', 0)) != 0 else ""}
                    <hr style="margin: 8px 0; border: 0; border-top: 1px solid #94A3B8;">
                    <div style="display: flex; justify-content: space-between; font-size: 15px; color: #004B87;">
                        <strong>Grand Total:</strong>
                        <strong>{format_inr(fin.get('grand_total', 0))}</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c1:
            st.info(f"**Amount in Words:**\n{fin.get('grand_total_in_words', '')}")

        # Commercial Terms
        sec_num2 = "5" if context.quotation_format == "plant_equipment" else "2"
        if context.commercial_terms:
            st.markdown(f'<div class="doc-section-h1">{sec_num2}. COMMERCIAL TERMS & CONDITIONS</div>', unsafe_allow_html=True)
            for idx, term in enumerate(context.commercial_terms, 1):
                st.markdown(f"**{sec_num2}.{idx} {term.get('title', '')}:** {term.get('text', '')}")

        # Agreement Terms
        if context.quotation_format == "plant_equipment" and context.agreement_terms:
            st.markdown('<div class="doc-section-h1">6. AGREEMENT TERMS & CONDITIONS</div>', unsafe_allow_html=True)
            for idx, term in enumerate(context.agreement_terms, 1):
                st.markdown(f"**6.{idx} {term.get('title', '')}:** {term.get('text', '')}")

        # Custom Sections
        if context.custom_sections:
            for csec in sorted(context.custom_sections, key=lambda s: s.get("order", 0)):
                if csec.get("title") and csec.get("content"):
                    st.markdown(f'<div class="doc-section-h2">{csec.get("title")}</div>', unsafe_allow_html=True)
                    st.write(csec.get("content"))

        # Signoff Block
        st.markdown(
            f"""
            <div style="display: flex; justify-content: space-between; margin-top: 30px; padding-top: 20px; border-top: 1px solid #CBD5E1;">
                <div style="width: 48%;">
                    <strong style="color: #004B87;">For {context.company_name}</strong><br><br><br>
                    <strong>{context.signatory.get('name', 'Authorized Signatory')}</strong><br>
                    <span style="color: #64748B; font-size: 12px;">{context.signatory.get('designation', 'Authorized Signatory')} · {context.city_label} Office</span>
                </div>
                <div style="width: 48%; text-align: right;">
                    <strong>Accepted & Confirmed by:</strong><br>
                    M/s {cust.get('company_name', 'Client')}<br><br><br>
                    <span style="color: #64748B; font-size: 12px;">Authorized Signatory & Seal</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_commercial_content_preview(context):
    """Readable saved-content preview; only the converted PDF is a layout preview."""
    from html import escape
    def text(value): return escape(str(value or '')).replace('\n','<br>')
    c=context.customer
    from services.commercial import customer_address
    address=customer_address(c)
    terms=''.join(f"<tr><td>{text(t['title'])}</td><td>{text(t['text'])}</td></tr>" for t in context.commercial_terms)
    amount=context.pricing_items[0]['rate']
    st.markdown(f"""<div style="font-family:'Times New Roman';font-size:16px;background:white;padding:24px;">
    <div style="display:flex;justify-content:space-between;font-weight:bold"><span>{text(context.quotation_number)}</span><span>Date: {text(context.quotation_date)}</span></div>
    <p><b>To,<br>{text(c.get('company_name'))}<br>{text(address)}<br>Site: {text(c.get('site_location'))}</b></p>
    <p><b>Kind Attn: {text(c.get('contact_person'))}</b></p>
    <p style="text-align:center;color:#215e99;font-size:19px"><b><u>Subject: {text(context.subject)}</u></b></p>
    <p>Dear Sir,</p><table border="1" cellspacing="0" cellpadding="6" width="100%"><tr><th>Sr. No.</th><th>Description</th><th>Amount</th></tr><tr><td style="text-align:center">1</td><td>{text(context.pricing_items[0]['item_name'])}</td><td style="text-align:center">{text(format_inr(amount))}</td></tr></table>
    <p style="font-size:21px;color:#215e99"><b><u>Commercial Terms</u></b></p><table border="1" cellspacing="0" cellpadding="6" width="100%"><tr><th>Terms</th><th>Details</th></tr>{terms}</table>
    <p>For,<br><b>Nirmaan WaterTech Solutions Pvt. Ltd.</b></p><p>{text(context.signatory.get('name'))}<br>{text(context.signatory.get('email'))}</p></div>""",unsafe_allow_html=True)
