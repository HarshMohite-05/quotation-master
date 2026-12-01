"""Plant & Equipment quotation format defaults and reference constants."""

from __future__ import annotations

import re
from typing import Any

NIRMAAN_BLUE_HEX = "1A6CA8"

FIXED_INTRO_TEMPLATE = (
    "We sincerely thank you for the opportunity to partner with your esteemed organization. "
    "With reference to our recent technical discussions, we are pleased to present our detailed "
    "techno-commercial proposal for the design, engineering, manufacturing, and supply of the {plant_name}. "
    "At Nirmaan, our core focus is engineering sustainable, high-performance water treatment infrastructure. "
    "This proposed system has been meticulously tailored to align with your specific inlet parameters and "
    "operational goals, ensuring optimal efficiency, long-term reliability, and compliance with the highest "
    "industry standards."
)

DEFAULT_CLOSING_INFO = {
    "company": "Nirmaan WaterTech Solutions Pvt. Ltd.",
    "signatory_name": "",
    "email": "info@nirmaanwatertech.com",
    "designation": "Authorized Signatory",
}

STANDARD_COMMERCIAL_TERMS: list[dict[str, Any]] = [
    {
        "id": "taxes",
        "title": "Taxes",
        "text": "18% GST Extra",
        "options": ["18% GST Extra"],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "transportation",
        "title": "Transportation",
        "text": "",
        "options": [
            "Included in quoted price",
            "Extra as Actual",
        ],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "packaging",
        "title": "Packaging and forwarding",
        "text": "Inclusive in the quoted price",
        "options": ["Inclusive in the quoted price", "Extra as Actual"],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "erection",
        "title": "Erection, Commissioning & Supervision",
        "text": "Unskilled labour for site fabrication (if any) & pre-commissioning to be provided by client.",
        "options": [
            "Unskilled labour for site fabrication (if any) & pre-commissioning to be provided by client."
        ],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "payment",
        "title": "Payment Terms",
        "text": (
            "a) 50% advance along with Purchase Order\n"
            "b) 40% before delivery of the system\n"
            "c) 10% after successful installation of the system"
        ),
        "options": [
            (
                "a) 50% advance along with Purchase Order\n"
                "b) 40% before delivery of the system\n"
                "c) 10% after successful installation of the system"
            ),
            "50% Advance with PO, 50% after delivery",
            "100% advance",
        ],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "delivery",
        "title": "Delivery",
        "text": "3–4 weeks from date of receipt of Purchase Order or advance payment, whichever is later.",
        "options": [
            "3–4 weeks from date of receipt of Purchase Order or advance payment, whichever is later.",
            "12-14 days from date of PO and Advance",
        ],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "validity",
        "title": "Validity",
        "text": "30 days from the date of offer.",
        "options": ["30 days from the date of offer.", "15 days from the date of offer."],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "warranty",
        "title": "Standard Warranty",
        "text": "12 months from date of installation.",
        "options": [
            "12 months from date of installation.",
            "12 months from date of supply.",
        ],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "installation",
        "title": "Installation",
        "text": "Inclusive",
        "options": ["Inclusive", "Extra at Actual", "Excluded"],
        "selected": True,
        "origin": "Nirmaan standard",
        "is_default": True,
    },
    {
        "id": "extended_warranty",
        "title": "Extended Warranty",
        "text": "",
        "options": [
            "",
            "Available upon request.",
            "12 months additional upon payment of 5%",
        ],
        "selected": False,
        "is_default": False,
    },
]

STANDARD_AGREEMENT_TERMS: list[dict[str, Any]] = [
    {
        "id": "variation_scope",
        "title": "Variation / Addition in Scope of Work",
        "text": (
            "The scope of supply is limited to the equipment specified in the proposal. "
            "Any subsequent additions or alterations will be considered, provided they are feasible, "
            "and the prices and delivery period are adjusted accordingly. Nirmaan WaterTech Solutions "
            "reserves the right to change the specifications of any component for better system "
            "efficiency without prior notice."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "commissioning",
        "title": "Commissioning",
        "text": (
            "The Purchaser is responsible for making all necessary arrangements and providing all "
            "facilities and materials required to conduct pre-commissioning tests before the date of "
            "readiness as intimated by us. If there is any delay on the Purchaser’s part, the Purchaser "
            "will release all payments that would have been due upon commissioning. Lodging and boarding "
            "for the agreed period will be the client’s responsibility."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "operating_personnel",
        "title": "Operating Personnel",
        "text": (
            "The Purchaser will ensure that their operating personnel are available before "
            "pre-commissioning to witness all commissioning tests and verify all guaranteed parameters."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "acceptance",
        "title": "Acceptance of Treatment Plant",
        "text": (
            "If the plant is not commissioned within 30 days of supply due to non-availability "
            "of effluent or any other reason, the plant will be deemed successfully commissioned."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "warranty",
        "title": "Warranty of Equipment",
        "text": (
            "All equipment undergoes thorough inspection before dispatch. Our liability for any defect "
            "or failure is limited to repair or replacement, valid for 12 months from commissioning or "
            "last invoiced dispatch, whichever is earlier. Bought-out components are warranted only to "
            "the extent of our suppliers’ guarantees. The warranty does not cover normal wear and tear "
            "or damages from mal-operation or accidents."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "warehousing",
        "title": "Warehousing Charges",
        "text": (
            "If dispatches are delayed due to the Purchaser’s instructions, warehousing expenses will "
            "be payable at 2% of the consignment value per month or part thereof."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "excess_materials",
        "title": "Excess Materials",
        "text": (
            "To ensure smooth and uninterrupted erection and commissioning, we will send spare items "
            "to the site. Any items that remain unused will remain our property and will be removed by us."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "force_majeure",
        "title": "Force Measures",
        "text": (
            "We will not be liable for delays in delivery or completion of work if we or our subcontractors "
            "/ suppliers are prevented from fulfilling our obligations under the contract due to causes "
            "beyond our reasonable control, including but not limited to war, invasion, riots, civil "
            "commotion, labour disturbances, strikes, epidemics, fire, earthquakes, floods, government "
            "orders and restrictions, or damage to or breakdown of plant, machinery, and equipment."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "consequential_damages",
        "title": "Consequential Damages",
        "text": (
            "Neither party shall be liable to the other for any loss of profits or any similar indirect "
            "damages in respect of the project."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
    {
        "id": "general",
        "title": "General",
        "text": (
            "Any conditions or other matters related to this offer that are not expressly stipulated "
            "will be subject to mutual discussions and agreement at the time of accepting the order."
        ),
        "selected": True,
        "origin": "Nirmaan standard",
    },
]


def normalize_subject_and_plant_name(
    user_input: str, fallback: str = "Industrial Water Treatment Solution"
) -> tuple[str, str]:
    """Extracts clean plant name and standardized centered Subject line without duplicating prefixes.

    Example: '250 KLD MBBR STP Plant' ->
      clean_plant_name: '250 KLD MBBR STP Plant'
      subject_line: 'Subject: Quotation for 250 KLD MBBR STP Plant'
    """
    s = str(user_input or "").strip()
    s = re.sub(r"^(?:subject|sub)\s*[:–-]\s*", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^(?:quotation\s+for\s+)+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^(?:subject|sub)\s*[:–-]\s*", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^(?:quotation\s+for\s+)+", "", s, flags=re.IGNORECASE).strip()
    from services.text_formatting import format_engineering_units
    clean = format_engineering_units(s or fallback)
    full_line = f"Subject: Quotation for {clean}"
    return clean, full_line


def build_fixed_introduction(plant_name: str) -> str:
    """Builds the exact introduction paragraph replacing only [Plant Name]."""
    clean_name, _ = normalize_subject_and_plant_name(plant_name)
    return FIXED_INTRO_TEMPLATE.format(plant_name=clean_name)
