"""Search output (grep, ripgrep): the first matches per file, then a count of the rest."""

from __future__ import annotations

import re

from ..markers import Ctx
from ..protect import ERROR

MATCH = re.compile(r"^([^\s:]*[./][^\s:]*):(\d+)(?::\d+)?:(.*)$")
PER_FILE = 5


def cap_search_per_file(text: str, ctx: Ctx, per_file: int = PER_FILE) -> str:
    lines = text.split("\n")
    seen: dict[str, int] = {}
    omitted: dict[str, list[int]] = {}
    for i, ln in enumerate(lines):
        m = MATCH.match(ln)
        if not m:
            continue
        f = m.group(1)
        seen[f] = seen.get(f, 0) + 1
        if seen[f] > per_file and not ERROR.search(m.group(3)):
            omitted.setdefault(f, []).append(i)
    marks: dict[int, str] = {}
    drop: set[int] = set()
    for f, idx in omitted.items():
        marks[idx[0]] = ctx.mark(
            "cap-search-per-file", "\n".join(lines[i] for i in idx), f"{len(idx)} more matches in {f}"
        )
        drop.update(idx)
    out: list[str] = []
    for i, ln in enumerate(lines):
        if i in marks:
            out.append(marks[i])
        elif i not in drop:
            out.append(ln)
    return "\n".join(out)
