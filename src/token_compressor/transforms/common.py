"""Transforms for every kind of output."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable

from ..markers import Ctx
from ..protect import protected_lines

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
BLOB = re.compile(r"[A-Za-z0-9+/_-]{200,}={0,2}|\b[0-9a-fA-F]{128,}\b")


def strip_ansi(text: str, ctx: Ctx) -> str:
    out, n = ANSI.subn("", text)
    if n:
        ctx.count("strip-ansi", n)
    return out


def normalize_whitespace(text: str, ctx: Ctx) -> str:
    """Trailing spaces off, runs of blank lines down to one. Nothing readable is lost."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    out: list[str] = []
    for ln in lines:
        if not ln and out and not out[-1]:
            continue
        out.append(ln)
    res = "\n".join(out)
    if res != text:
        ctx.count("normalize-whitespace")
    return res


def replace_blobs(text: str, ctx: Ctx) -> str:
    def sub(m: re.Match[str]) -> str:
        b = m.group(0)
        return ctx.mark("replace-blobs", b, f"blob {len(b)} chars sha256:{hashlib.sha256(b.encode()).hexdigest()[:8]}")

    return BLOB.sub(sub, text)


def truncate_middle(
    text: str, ctx: Ctx, max_tokens: int, count: Callable[[str], int], protect: set[int] | None = None
) -> str:
    """Last resort: remove unprotected lines from the middle outward until the text fits. Protected lines and the first and last five stay."""
    lines = text.split("\n")
    if count(text) <= max_tokens or len(lines) <= 12:
        return text
    prot = (
        (protect if protect is not None else protected_lines(lines, ctx.context))
        | set(range(5))
        | set(range(len(lines) - 5, len(lines)))
    )
    mid = len(lines) / 2
    removable = sorted((i for i in range(len(lines)) if i not in prot), key=lambda i: (abs(i - mid), i))
    lo, hi = 0, len(removable)
    while lo < hi:
        m = (lo + hi) // 2
        gone = set(removable[:m])
        if count("\n".join(ln for i, ln in enumerate(lines) if i not in gone)) + 12 <= max_tokens:
            hi = m
        else:
            lo = m + 1
    if not lo:
        return text
    gone = set(removable[:lo])
    out: list[str] = []
    i = 0
    while i < len(lines):
        if i in gone:
            j = i
            while j < len(lines) and j in gone:
                j += 1
            out.append(ctx.mark("truncate-middle", "\n".join(lines[i:j]), f"cut {j - i} line(s)"))
            i = j
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)
