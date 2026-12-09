from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from ai.client import default_ai_client
from ai.response_validation import validate_json_schema

PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "extract_plant_equipment.txt"


def extract_with_ai_assistance(raw_text: str) -> Optional[dict[str, Any]]:
    """Compatibility wrapper for callers expecting only verified candidate data."""
    return extract_with_ai_diagnostics(raw_text)[0]


def extract_with_ai_diagnostics(raw_text: str) -> tuple[Optional[dict[str, Any]], str]:
    """Uses LLM to assist with structured extraction when direct heuristics are incomplete."""
    if not default_ai_client.is_available:
        return None, "AI is not configured. Set the API key for AI_PROVIDER in .streamlit/secrets.toml and restart the app."
    if not raw_text.strip():
        return None, "No readable source text is available. Check the uploaded document or enter fields manually."

    sys_prompt = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else "Extract technical specs."

    messages = [
        {"role": "system", "content": sys_prompt},
        {
            "role": "user",
            "content": (
                "Extract structured fields from this vendor quotation in JSON format with keys:\n"
                "'customer_name', 'plant_name', 'capacity', 'design_parameters', 'equipment_list'.\n\n"
                f"Vendor Document Text (truncated):\n\"\"\"{raw_text[:24000]}\"\"\""
            ),
        },
    ]

    import re
    options = {"temperature": 0.1, "max_tokens": 6000,
               "response_format": {"type": "json_object"}}
    if getattr(default_ai_client, "model", "") in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}:
        options["reasoning_effort"] = "low"
    failure = "AI returned an invalid response."
    source_numbers = set(re.findall(r"\d+(?:[.,]\d+)*", raw_text))
    for attempt in range(2):
        success, content, reason = default_ai_client.chat_completion(messages, **options)
        if not success:
            failure = content
            if reason in {"no_api_key", "invalid_api_key"}:
                break
            # Retry only transient errors, truncation, or provider JSON validation failures.
            if not (reason in {"request_exception", "response_truncated"}
                    or any(code in str(reason) + content for code in
                           ["429", "500", "502", "503", "504", "json_validate_failed"])):
                break
            if "json_validate_failed" in str(reason):
                options.pop("response_format", None)
            continue
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
        is_valid, data, error = validate_json_schema(content, ["equipment_list"])
        if not is_valid:
            failure = "AI returned incomplete or malformed structured fields."
        elif not isinstance(data.get("equipment_list"), list) or any(
            not isinstance(item, dict) for item in data["equipment_list"]
        ):
            failure = "AI returned an invalid equipment list."
        else:
            candidate_numbers = set(re.findall(r"\d+(?:[.,]\d+)*", json.dumps(data)))
            if candidate_numbers.issubset(source_numbers):
                return data, "AI candidates are ready for manual review; no draft values were changed."
            failure = "AI suggested numeric values absent from the source; those candidates were rejected."
        if attempt == 0:
            messages.append({"role": "user", "content": (
                "Return one complete JSON object with equipment_list as an array of objects. "
                "Copy numbers exactly from the source; never infer, calculate, or invent values. "
                "Use null or empty values for missing facts. Do not include Markdown fences."
            )})
    return None, failure + " Your extracted draft is preserved; you can continue manual review."
