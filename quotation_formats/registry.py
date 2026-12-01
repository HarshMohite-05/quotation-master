from __future__ import annotations

from typing import Any, Type

from quotation_formats.commercial import CommercialFormat
from quotation_formats.miscellaneous import MiscellaneousFormat
from quotation_formats.plant_equipment import PlantEquipmentFormat

_FORMATS: dict[str, Any] = {
    PlantEquipmentFormat.KEY: PlantEquipmentFormat,
    MiscellaneousFormat.KEY: MiscellaneousFormat,
    CommercialFormat.KEY: CommercialFormat,
}


def get_format_handler(format_key: str):
    return _FORMATS.get(format_key.lower())


def list_formats() -> list[dict[str, Any]]:
    return [
        {
            "key": handler.KEY,
            "label": handler.LABEL,
            "description": handler.DESCRIPTION,
            "requires_vendor_upload": handler.REQUIRES_VENDOR_UPLOAD,
        }
        for handler in _FORMATS.values()
    ]
