"""Lines that must survive: errors with context, path:line references, error-looking exception names."""

from __future__ import annotations

import re

ERROR = re.compile(
    r"(?i)\b(error|err|warn(?:ing)?|fail(?:ed|ure|ing)?|fatal|panic|exception|traceback|assert(?:ion)?|critical|denied|refused|timed? ?out|segfault)\b|\b\w+(?:Error|Exception)\b|\bTraceback \(most recent"
)
PATH_LINE = re.compile(r"(?:[\w.~/\\-]+[/\\])?[\w.-]+\.\w{1,6}:\d+(?::\d+)?")


def protected_lines(lines: list[str], context: int = 2) -> set[int]:
    """Indexes to keep: every error-looking line with `context` lines either side, and every line that holds a path:line reference."""
    keep: set[int] = set()
    for i, line in enumerate(lines):
        if ERROR.search(line):
            keep.update(range(max(0, i - context), min(len(lines), i + context + 1)))
        if PATH_LINE.search(line):
            keep.add(i)
    return keep
