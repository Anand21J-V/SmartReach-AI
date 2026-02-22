"""
core/utils.py
═════════════
Shared utility functions: JSON parsing, email extraction, pattern generation.
"""

import re
import json
from typing import Any, List


def safe_json_loads(text: str) -> Any:
    """Robustly parse JSON from LLM output, handling markdown fences and control chars."""
    text = re.sub(r"```json\s*|```\s*", "", text).strip()
    first_brace   = text.find("{")
    first_bracket = text.find("[")
    if first_brace == -1 and first_bracket == -1:
        raise ValueError("No JSON found")
    if first_brace != -1 and (first_bracket == -1 or first_brace < first_bracket):
        open_ch, close_ch, start = "{", "}", first_brace
    else:
        open_ch, close_ch, start = "[", "]", first_bracket
    depth, end = 0, start
    for i, ch in enumerate(text[start:], start):
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    raw = text[start:end]

    def _repair(s: str) -> str:
        result, in_string, i = [], False, 0
        while i < len(s):
            ch = s[i]
            if ch == "\\" and in_string:
                result.append(ch)
                i += 1
                if i < len(s):
                    result.append(s[i])
            elif ch == '"':
                in_string = not in_string
                result.append(ch)
            elif in_string:
                if   ch == "\n": result.append("\\n")
                elif ch == "\r": result.append("\\r")
                elif ch == "\t": result.append("\\t")
                elif ord(ch) < 0x20: result.append(f"\\u{ord(ch):04x}")
                else: result.append(ch)
            else:
                result.append(ch)
            i += 1
        return "".join(result)

    return json.loads(_repair(raw))


def extract_emails(text: str) -> List[str]:
    """Extract all email addresses from a block of text."""
    return re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)


def email_variations(name: str, domain: str) -> List[str]:
    """Generate common email format guesses from a person's name and domain."""
    parts = name.lower().replace(",", "").split()
    if len(parts) >= 2:
        f, l = parts[0], parts[-1]
        return [f"{f}@{domain}", f"{f}.{l}@{domain}", f"{f[0]}{l}@{domain}"]
    return [f"{parts[0]}@{domain}"] if parts else []
