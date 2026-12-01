from __future__ import annotations

from typing import Any


class MiscellaneousFormat:
    KEY = "miscellaneous"
    LABEL = "Miscellaneous Quotation"
    DESCRIPTION = (
        "Consumables, spares, dosing pumps, modifications and services with flexible middle "
        "content and fixed pricing, commercial and agreement terms."
    )
    REQUIRES_VENDOR_UPLOAD = False

    @staticmethod
    def default_snapshot() -> dict[str, Any]:
        return {'quotation_format': 'miscellaneous', 'subject': '', 'technical': {}, 'scope': {}, 'pricing': {'overall_discount': '0.00', 'additional_charges': '0.00'}, 'signatory': {}, 'custom_sections': []}

    @staticmethod
    def default_items() -> list[dict[str, Any]]:
        return []
