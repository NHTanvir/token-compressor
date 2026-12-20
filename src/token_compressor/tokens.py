"""Token counts: tiktoken when installed, otherwise bytes/4, and the result says which one it was."""

from __future__ import annotations

import importlib
from typing import Any

_enc: Any = None
_tried = False


def _encoder() -> Any:
    global _enc, _tried
    if not _tried:
        _tried = True
        try:
            _enc = importlib.import_module("tiktoken").get_encoding("o200k_base")
        except Exception:
            _enc = None
    return _enc


def count(text: str, exact: bool = True) -> tuple[int, bool]:
    """(tokens, estimated). The estimate is the UTF-8 byte length divided by 4, rounded up."""
    enc = _encoder() if exact else None
    if enc is not None:
        return len(enc.encode(text, disallowed_special=())), False
    return (len(text.encode("utf-8")) + 3) // 4, True
