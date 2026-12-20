"""Logs: fold identical runs and runs of lines that only differ in numbers, ids and timestamps."""

from __future__ import annotations

import re

from ..markers import Ctx
from ..protect import protected_lines

_MASKS = [
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<ts>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<uuid>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b|\b[0-9a-fA-F]{8,}\b"), "<hex>"),
    (re.compile(r"\d+"), "<n>"),
]


def mask(line: str) -> str:
    for rx, rep in _MASKS:
        line = rx.sub(rep, line)
    return line


def _label(line: str) -> str:
    s = line.strip()
    return s if len(s) <= 60 else s[:57] + "..."


def fold_repeats(text: str, ctx: Ctx) -> str:
    """Three or more identical lines in a row: the first line, then one marker with the count."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        j = i
        while j + 1 < len(lines) and lines[j + 1] == lines[i]:
            j += 1
        n = j - i + 1
        if n >= 3 and lines[i].strip():
            out.append(lines[i])
            out.append(ctx.mark("fold-repeats", "\n".join(lines[i + 1 : j + 1]), f"×{n} identical"))
        else:
            out.extend(lines[i : j + 1])
        i = j + 1
    return "\n".join(out)


def fold_templates(text: str, ctx: Ctx) -> str:
    """Four or more lines in a row that match after masking numbers, hex, uuids and timestamps: first line, a marker, last line. Protected lines are never folded."""
    lines = text.split("\n")
    prot = protected_lines(lines, ctx.context)
    out: list[str] = []
    i = 0
    while i < len(lines):
        if i in prot or not lines[i].strip():
            out.append(lines[i])
            i += 1
            continue
        key = mask(lines[i])
        j = i
        while j + 1 < len(lines) and (j + 1) not in prot and mask(lines[j + 1]) == key:
            j += 1
        n = j - i + 1
        if n >= 4:
            out.append(lines[i])
            out.append(
                ctx.mark(
                    "fold-templates", "\n".join(lines[i + 1 : j]), f'folded {n - 2} lines like "{_label(lines[i])}"'
                )
            )
            out.append(lines[j])
        else:
            out.extend(lines[i : j + 1])
        i = j + 1
    return "\n".join(out)
