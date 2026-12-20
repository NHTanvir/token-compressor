"""JSON: long arrays of similar objects keep a sample plus every item that looks like an error."""

from __future__ import annotations

import json as _json
from typing import Any

from ..markers import Ctx

HEAD, TAIL, MIN_ITEMS = 5, 1, 20
ERROR_KEYS = ("error", "errors", "exception", "err", "failure")
STATUS_KEYS = ("status", "status_code", "code", "http_status")


def is_error_item(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    for k, v in item.items():
        lk = str(k).lower()
        if lk in ERROR_KEYS and v not in (None, "", [], {}, False):
            return True
        if lk in STATUS_KEYS and isinstance(v, int) and not isinstance(v, bool) and v >= 400:
            return True
    return False


def _schema(items: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, set[str]] = {}
    for it in items:
        for k, v in it.items():
            out.setdefault(k, set()).add(type(v).__name__)
    return {k: "|".join(sorted(v)) for k, v in out.items()}


def _walk(v: Any, ctx: Ctx) -> Any:
    if isinstance(v, dict):
        return {k: _walk(x, ctx) for k, x in v.items()}
    if isinstance(v, list):
        if len(v) > MIN_ITEMS and all(isinstance(x, dict) for x in v):
            keep = {i for i in range(len(v)) if i < HEAD or i >= len(v) - TAIL or is_error_item(v[i])}
            omitted = [x for i, x in enumerate(v) if i not in keep]
            if omitted:
                original = _json.dumps(omitted, ensure_ascii=False, separators=(",", ":"))
                tag = ctx.mark("sample-json-array", original, f"{len(omitted)} similar objects omitted")
                kept = [_walk(x, ctx) for i, x in enumerate(v) if i in keep]
                sid = tag[4:10] if tag.startswith("[tc:") else None
                kept.insert(min(HEAD, len(kept)), {"_tc": sid, "omitted": len(omitted), "schema": _schema(omitted)})
                return kept
        return [_walk(x, ctx) for x in v]
    return v


def sample_json_array(text: str, ctx: Ctx) -> str:
    try:
        data = _json.loads(text)
    except _json.JSONDecodeError:
        return text
    return _json.dumps(_walk(data, ctx), ensure_ascii=False, separators=(",", ":"))
