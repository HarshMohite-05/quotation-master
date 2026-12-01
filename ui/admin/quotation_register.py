from __future__ import annotations

import streamlit as st

from database.repositories import quotations as quotations_repo
from models.user import User
from services.exports import export_quotation_register_csv


def render_quotation_register(actor: User) -> None:
    st.markdown("### Executive Quotation Register")
    st.caption("Consolidated master register of all company quotations across Mumbai and Ahmedabad.")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        s_query = st.text_input("Search (Ref No, Customer, Subject)", placeholder="Search...")
    with c2:
        f_filter = st.selectbox("Format", ["All", "plant_equipment", "miscellaneous", "commercial"])
    with c3:
        c_filter = st.selectbox("Office", ["All", "mumbai", "ahmedabad"])
    with c4:
        st_filter = st.selectbox("Status", ["All", "Draft", "Under Review", "Approved", "Generated", "Sent", "Revised"])

    q_format = None if f_filter == "All" else f_filter
    city = None if c_filter == "All" else c_filter
    status = None if st_filter == "All" else st_filter

    rows = quotations_repo.list_quotations(
        search=s_query,
        quotation_format=q_format,
        city=city,
        status=status,
        limit=500,
    )

    # Download CSV button
    csv_data = export_quotation_register_csv(actor, search=s_query, quotation_format=q_format, city=city, status=status)
    st.download_button(
        "📥 Export Register to CSV",
        data=csv_data,
        file_name="Nirmaan_Quotation_Register.csv",
        mime="text/csv",
    )

    if not rows:
        st.info("No quotations found matching the filters.")
        return

    # Table display
    display_data = []
    for r in rows:
        display_data.append({
            "Quotation No": r.get("quotation_number"),
            "Rev": f"R{r.get('current_revision_number', 0)}",
            "Customer": r.get("customer_name") or "N/A",
            "Location": r.get("customer_city") or "-",
            "Format": r.get("quotation_format", "").replace("_", " ").title(),
            "City": r.get("city", "").title(),
            "Status": r.get("status"),
            "Owner": r.get("created_by_name") or "-",
            "Created Date": r.get("created_at").strftime("%d-%b-%Y") if r.get("created_at") else "",
        })

    st.dataframe(display_data, use_container_width=True, hide_index=True)
