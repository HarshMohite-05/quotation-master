from __future__ import annotations

from typing import Any


class CommercialFormat:
    KEY = "commercial"
    LABEL = "Commercial Quotation"
    DESCRIPTION = "Direct-entry lump-sum quotation with customer details, selected commercial terms and city sign-off."
    REQUIRES_VENDOR_UPLOAD = False

    @staticmethod
    def default_snapshot() -> dict[str, Any]:
        return {'quotation_format': 'commercial', 'subject': '', 'technical': {}, 'scope': {}, 'pricing': {'overall_discount': '0.00', 'additional_charges': '0.00'}, 'signatory': {}, 'custom_sections': []}

    @staticmethod
    def default_items() -> list[dict[str, Any]]:
        return []
