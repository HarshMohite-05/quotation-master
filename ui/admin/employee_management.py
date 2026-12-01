from __future__ import annotations

import streamlit as st

from models.user import User
from services.employees import (
    create_employee,
    import_employees_from_csv,
    list_employees,
    reset_employee_password,
    set_employee_status,
)


def render_employee_management(actor: User) -> None:
    st.markdown("### Employee Management")
    st.caption("Manage company users, system roles, and account access.")

    tab_list, tab_add, tab_import = st.tabs(["Employees Register", "+ Add Employee", "Bulk CSV Import"])

    with tab_list:
        employees = list_employees()
        search = st.text_input("Search Employees (by name, email, ID)", placeholder="Search...")
        filtered = employees
        if search:
            s_low = search.lower()
            filtered = [
                e for e in employees
                if s_low in e.full_name.lower() or s_low in e.email.lower() or s_low in e.employee_id.lower()
            ]

        for emp in filtered:
            with st.container():
                c1, c2, c3, c4 = st.columns([2, 1.5, 1.5, 2])
                with c1:
                    st.markdown(f"**{emp.full_name}** ({emp.employee_id})")
                    st.caption(f"Email: {emp.email}")
                with c2:
                    st.markdown(f"**Role:** `{emp.role.title()}`")
                    st.caption(f"City: {emp.city.title() if emp.city else 'All'}")
                with c3:
                    stt = "Active" if emp.is_active else "Inactive"
                    st.markdown(f"Status: **{stt}**")
                    if emp.id != actor.id:
                        if st.button("Deactivate" if emp.is_active else "Activate", key=f"tgl_{emp.id}"):
                            set_employee_status(actor, emp.id, not emp.is_active)
                            st.rerun()
                with c4:
                    with st.popover("Reset Password"):
                        new_pwd = st.text_input("New Password", type="password", key=f"npwd_{emp.id}")
                        if st.button("Confirm Reset", key=f"btn_npwd_{emp.id}"):
                            try:
                                reset_employee_password(actor, emp.id, new_pwd)
                                st.success("Password reset successfully!")
                            except Exception as ex:
                                st.error(str(ex))
                st.divider()

    with tab_add:
        with st.form("create_employee_form"):
            col1, col2 = st.columns(2)
            with col1:
                e_id = st.text_input("Employee ID *", placeholder="e.g. EMP002")
                e_name = st.text_input("Full Name *", placeholder="e.g. Rahul Sharma")
                e_email = st.text_input("Email *", placeholder="e.g. rahul@nirmaanwatertech.com")
            with col2:
                e_role = st.selectbox("Role *", ["employee", "director", "admin"], format_func=lambda r: r.title())
                e_city = st.selectbox("Assigned City Office", ["Mumbai", "Ahmedabad", "None"])
                e_pwd = st.text_input("Initial Password (optional, user can set upon first login)", type="password")

            submitted = st.form_submit_button("Create Employee", type="primary")
            if submitted:
                if not e_id or not e_name or not e_email:
                    st.error("Employee ID, Full Name, and Email are required.")
                else:
                    try:
                        create_employee(
                            actor,
                            employee_id=e_id,
                            email=e_email,
                            full_name=e_name,
                            role=e_role,
                            city=None if e_city == "None" else e_city.lower(),
                            password=e_pwd if e_pwd else None,
                        )
                        st.success(f"Employee {e_name} created successfully!")
                        st.rerun()
                    except Exception as err:
                        st.error(str(err))

    with tab_import:
        st.markdown("#### Import Employees via CSV")
        st.caption("Upload CSV with columns: `employee_id,email,full_name,role,city`")
        csv_file = st.file_uploader("Choose CSV file", type=["csv"], key="emp_csv_upload")
        if csv_file is not None:
            if st.button("Run Import", type="primary"):
                content = csv_file.read()
                count, errors = import_employees_from_csv(actor, content)
                st.success(f"Successfully imported {count} employee(s)!")
                if errors:
                    st.warning("Some rows were skipped:")
                    for e in errors:
                        st.write(f"• {e}")
                st.rerun()
