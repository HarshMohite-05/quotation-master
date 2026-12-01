from __future__ import annotations

from typing import Any


from quotation_formats.plant_equipment_defaults import (
    DEFAULT_CLOSING_INFO,
    STANDARD_AGREEMENT_TERMS,
    STANDARD_COMMERCIAL_TERMS,
)


class PlantEquipmentFormat:
    KEY = "plant_equipment"
    LABEL = "Plant & Equipment"
    DESCRIPTION = (
        "Engineered industrial water & wastewater systems (RO, DM, UF, Softeners, STP, ETP). "
        "Supports vendor quotation extraction, P&ID/equipment BOM, scope matrices, technical parameters, and skid images."
    )
    REQUIRES_VENDOR_UPLOAD = True

    @staticmethod
    def default_snapshot() -> dict[str, Any]:
        import copy
        return {
            "quotation_format": "plant_equipment",
            "subject": "",
            "plant_name": "",
            "add_image": False,
            "plant_image": None,
            "technical": {},
            "scope": {},
            "pricing": {"overall_discount": "0.00", "additional_charges": "0.00"},
            "pricing_items": [],
            "add_commercial_terms": True,
            "commercial_terms": copy.deepcopy(STANDARD_COMMERCIAL_TERMS),
            "terms": copy.deepcopy(STANDARD_COMMERCIAL_TERMS),
            "add_agreement_terms": True,
            "agreement_terms": copy.deepcopy(STANDARD_AGREEMENT_TERMS),
            "signatory": {
                "name": DEFAULT_CLOSING_INFO["signatory_name"],
                "email": DEFAULT_CLOSING_INFO["email"],
                "designation": DEFAULT_CLOSING_INFO["designation"],
            },
            "custom_sections": [],
        }

    @staticmethod
    def default_equipment() -> list[dict[str, Any]]:
        return []

    @staticmethod
    def default_pricing() -> list[dict[str, Any]]:
        return []

