from __future__ import annotations

import json
from typing import Any


def validate_json_schema(content: str, required_keys: list[str]) -> tuple[bool, dict[str, Any], str]:
    """Validates that content is valid JSON containing the required top-level keys."""
    try:
        data = json.loads(content)
        if not isinstance(data, dict):
            return False, {}, "Response is not a JSON object."
        for k in required_keys:
            if k not in data:
                return False, data, f"Missing required key: {k}"
        return True, data, ""
    except Exception as e:
        return False, {}, f"Invalid JSON string: {e}"
