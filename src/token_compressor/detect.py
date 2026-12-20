"""What kind of output is this? Simple rules, in this order: diff, json, search, log (ten or more lines), otherwise text."""

from __future__ import annotations

import json
import re

SEARCH_LINE = re.compile(r"^[^\s:]*[./][^\s:]*:\d+(?::\d+)?:")


def detect(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if any(ln.startswith("diff --git ") for ln in lines) or (
        any(ln.startswith("@@ ") for ln in lines)
        and any(ln.startswith("--- ") for ln in lines)
        and any(ln.startswith("+++ ") for ln in lines)
    ):
        return "diff"
    s = text.strip()
    if s[:1] in "{[":
        try:
            json.loads(s)
            return "json"
        except json.JSONDecodeError:
            pass
    if len(lines) >= 3 and sum(1 for ln in lines if SEARCH_LINE.match(ln)) / len(lines) >= 0.6:
        return "search"
    return "log" if len(lines) >= 10 else "text"
