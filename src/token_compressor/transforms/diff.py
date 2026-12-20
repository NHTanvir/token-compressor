"""Unified diffs: every + and - line and every hunk header stays; unchanged context and lockfile bodies shrink."""

from __future__ import annotations

import fnmatch
import re

from ..markers import Ctx

LOCKFILES = (
    "*.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.lock",
    "Cargo.lock",
    "poetry.lock",
    "composer.lock",
    "go.sum",
)
HEADER = re.compile(r"^diff --git a/(.*) b/(.*)$")


def _sections(lines: list[str]) -> list[tuple[str | None, list[str]]]:
    """(file, lines) pieces; the first piece may be text before any `diff --git` line."""
    out: list[tuple[str | None, list[str]]] = []
    for ln in lines:
        m = HEADER.match(ln)
        if m:
            out.append((m.group(2), [ln]))
        elif out:
            out[-1][1].append(ln)
        else:
            out.append((None, [ln]))
    return out


def collapse_lockfile_diff(text: str, ctx: Ctx) -> str:
    out: list[str] = []
    for name, sec in _sections(text.split("\n")):
        base = (name or "").rsplit("/", 1)[-1]
        if name and any(fnmatch.fnmatch(base, p) for p in LOCKFILES) and len(sec) > 8:
            body = sec[1:]
            add = sum(1 for ln in body if ln.startswith("+") and not ln.startswith("+++"))
            rem = sum(1 for ln in body if ln.startswith("-") and not ln.startswith("---"))
            out.append(sec[0])
            out.append(ctx.mark("collapse-lockfile-diff", "\n".join(body), f"lockfile diff: +{add} −{rem} lines"))
        else:
            out.extend(sec)
    return "\n".join(out)


def collapse_diff_context(text: str, ctx: Ctx, keep: int = 3) -> str:
    """Within each hunk, runs of unchanged lines longer than 2×keep keep `keep` lines next to a change and a marker for the rest. The result reads well but is no longer a patch `git apply` accepts."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    in_hunk = False
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("@@"):
            in_hunk = True
        elif ln.startswith("diff --git ") or ln.startswith("--- ") or ln.startswith("+++ "):
            in_hunk = False
        if in_hunk and ln.startswith(" "):
            j = i
            while j < len(lines) and lines[j].startswith(" "):
                j += 1
            run = lines[i:j]
            before_change = (
                bool(out) and out[-1][:1] in "+-@" and not out[-1].startswith("--- ") and not out[-1].startswith("+++ ")
            )
            after_change = j < len(lines) and lines[j][:1] in "+-"
            head = keep if before_change else 0
            tail = keep if after_change else 0
            if len(run) > head + tail + 2:
                cut = run[head : len(run) - tail]
                out.extend(run[:head])
                out.append(ctx.mark("collapse-diff-context", "\n".join(cut), f"{len(cut)} unchanged lines"))
                out.extend(run[len(run) - tail :])
            else:
                out.extend(run)
            i = j
            continue
        out.append(ln)
        i += 1
    return "\n".join(out)
