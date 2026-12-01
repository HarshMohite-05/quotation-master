from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from ai.client import default_ai_client
from services.text_formatting import format_volume_units

PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "improve_language.txt"


# Protect literal values before editing instead of asking the model to reproduce them.
_PROTECTED = re.compile(
    r"https?://[^\s]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"\b[A-Za-z][A-Za-z0-9./_-]*\d[A-Za-z0-9./_-]*\b|"
    r"\d+(?:[.,]\d+)*|%|₹|"
    r"\b(?:ppm|KLD|m³|m3|kg|mm|cm|kW|HP|LPH|bar|Kirloskar|Schneider)\b",
    re.I,
)


def _mask_protected(text):
    values = {}
    def replace(match):
        marker = f"[[NWTS_PROTECTED_{len(values)}]]"
        values[marker] = match.group()
        return marker
    return _PROTECTED.sub(replace, text), values


def _restore_protected(suggestion, values):
    for marker in values:
        if suggestion.count(marker) != 1:
            return None
    restored = suggestion
    for marker, value in values.items():
        restored = restored.replace(marker, value)
    if '[[NWTS_PROTECTED_' in restored:
        return None
    return restored


def improve_quotation_language(
    original_text: str, context_label: str = "Technical Scope"
) -> dict[str, Any]:
    """Generates an improved professional phrasing suggestion while preserving technical terms.

    Returns:
        {
            "success": bool,
            "original": str,
            "suggested": str,
            "changes_summary": str,
            "message": str
        }
    """
    if not original_text or not original_text.strip():
        return {
            "success": False,
            "original": original_text,
            "suggested": "",
            "changes_summary": "",
            "message": "Text is empty.",
        }

    if not default_ai_client.is_available:
        return {
            "success": False,
            "original": original_text,
            "suggested": "",
            "changes_summary": "",
            "message": "AI suggestions are currently unavailable.",
        }

    sys_prompt = PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else "Improve professional wording."

    masked_text, protected_values = _mask_protected(original_text)
    sys_prompt += (
        "\nThe source may contain [[NWTS_PROTECTED_N]] markers. Preserve every marker "
        "exactly once, in its original context. These represent immutable values, units, "
        "models or contact details. Edit only the surrounding language; do not add facts."
    )
    messages = [
        {"role": "system", "content": sys_prompt},
        {
            "role": "user",
            "content": (
                f"Context: {context_label}\n"
                f"Original Text to Refine:\n\"\"\"{masked_text}\"\"\"\n\n"
                "Please output ONLY the improved wording, followed by 'SUMMARY OF CHANGES: <brief notes>' on the last line."
            ),
        },
    ]

    options = {"temperature": 0.1, "max_tokens": 4000}
    if getattr(default_ai_client, "model", "") in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}:
        options["reasoning_effort"] = "low"
    for attempt in range(2):
        success, content, _ = default_ai_client.chat_completion(messages, **options)
        if not success:
            return {"success": False, "original": original_text, "suggested": "",
                    "changes_summary": "", "message": content}
        parts = re.split(r"SUMMARY OF CHANGES\s*:", content, maxsplit=1, flags=re.I)
        candidate = parts[0].strip().strip('"')
        summary = parts[1].strip() if len(parts) > 1 else "Refined for professional clarity and flow."
        suggested = _restore_protected(candidate, protected_values)
        if suggested is not None:
            tokens = lambda value: Counter(m.group().lower() for m in _PROTECTED.finditer(value))
            if tokens(original_text) == tokens(suggested):
                break
        if attempt == 0:
            messages.append({"role": "user", "content": (
                "Try again using only the original masked source. Preserve every protected marker "
                "exactly once in its original context, without adding values or units. "
                "Make minimal grammar and spelling corrections only."
            )})
    else:
        return {"success": False, "original": original_text, "suggested": "",
                "changes_summary": "", "message": (
                    "The AI could not preserve all quotation values after retrying. "
                    "Your original text is unchanged. Try reviewing a shorter paragraph."
                )}
    return {
        "success": True,
        "original": original_text,
        "suggested": format_volume_units(suggested),
        "changes_summary": summary,
        "message": "Language suggestion generated successfully.",
    }
