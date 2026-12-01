from __future__ import annotations

from typing import Any

import streamlit as st

from config.settings import sop


def render_technical_form(technical_data: dict[str, Any], *, structured_water: bool = False) -> dict[str, Any]:
    """Renders plant specifications and technical parameters editor."""
    st.markdown("#### Plant & System Parameters")
    tech = dict(technical_data or {})

    plant_categories = sop().get("plant_categories", ["Reverse Osmosis (RO) Plant", "Demineralization (DM) Plant"])

    c1, c2 = st.columns(2)
    with c1:
        current_name = tech.get("plant_name", "Reverse Osmosis (RO) Plant")
        idx = plant_categories.index(current_name) if current_name in plant_categories else 0
        p_name = st.text_input("Plant / System Type", value=tech.get("plant_name", ""))
        p_cap = st.text_input("Design Capacity * (e.g. 5000 LPH, 25 m3/hr, 100 KLD)", value=tech.get("capacity", ""))
        p_app = st.text_input("Application (e.g. Boiler Feed, Process Water, Dialysis)", value=tech.get("application", ""))

    with c2:
        p_proc = st.text_area(
            "Process Description / Treatment Scheme",
            value=tech.get("process", ""),
            height=130,
        )

    # Design Parameters Sub-section
    st.markdown("##### Detailed Engineering Parameters")
    params = dict(tech.get("design_parameters", {}))

    col_p1, col_p2, col_p3 = st.columns(3)
    with col_p1:
        params["raw_water_tds"] = st.text_input("Feed / Raw Water TDS", value=params.get("raw_water_tds", ""))
        params["product_water_tds"] = st.text_input("Permeate / Treated TDS", value=params.get("product_water_tds", ""))
        params["recovery_rate"] = st.text_input("System Recovery %", value=params.get("recovery_rate", ""))

    with col_p2:
        params["operating_pressure"] = st.text_input("Operating Pressure", value=params.get("operating_pressure", ""))
        params["feed_flow_rate"] = st.text_input("Feed Flow Rate", value=params.get("feed_flow_rate", ""))
        params["permeate_flow_rate"] = st.text_input("Permeate Flow Rate", value=params.get("permeate_flow_rate", ""))

    with col_p3:
        params["moc_high_pressure"] = st.text_input("MOC (High Pressure Line)", value=params.get("moc_high_pressure", ""))
        params["moc_low_pressure"] = st.text_input("MOC (Low Pressure Line)", value=params.get("moc_low_pressure", ""))
        params["power_requirement"] = st.text_input("Connected Power Load", value=params.get("power_requirement", ""))

    tech["plant_name"] = p_name
    tech["capacity"] = p_cap
    tech["application"] = p_app
    tech["process"] = p_proc
    tech["design_parameters"] = params

    tech["assumptions"] = st.text_area("Assumptions", value=tech.get("assumptions", ""))
    if structured_water:
        return tech
    import json
    water = st.text_area("Raw / treated water table (JSON rows; retain all source columns)", value=json.dumps(tech.get("water_characteristics", [])))
    try:
        parsed = json.loads(water)
        if not isinstance(parsed, list) or any(not isinstance(row, list) for row in parsed): raise ValueError()
        tech["water_characteristics"] = parsed
    except (ValueError, TypeError): st.error("Enter a JSON list of rows.")
    return tech
