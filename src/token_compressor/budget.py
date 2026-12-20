"""Which transforms run, in what order: least lossy first, stopping as soon as the text fits."""

from __future__ import annotations

from collections.abc import Callable

from .markers import Ctx
from .protect import protected_lines
from .tokens import count
from .transforms import common, diff, log, search
from .transforms import json as jsonmod

ORDER = (
    "strip-ansi",
    "normalize-whitespace",
    "replace-blobs",
    "fold-repeats",
    "fold-templates",
    "collapse-lockfile-diff",
    "collapse-diff-context",
    "sample-json-array",
    "cap-search-per-file",
    "truncate-middle",
)
BASE = {"strip-ansi", "replace-blobs"}
FOR_KIND: dict[str, set[str]] = {
    "log": BASE | {"normalize-whitespace", "fold-repeats", "fold-templates"},
    "text": BASE | {"normalize-whitespace", "fold-repeats", "fold-templates"},
    "diff": BASE | {"collapse-lockfile-diff", "collapse-diff-context"},
    "json": BASE | {"sample-json-array"},
    "search": BASE | {"normalize-whitespace", "fold-repeats", "cap-search-per-file"},
}


def diff_protected(lines: list[str]) -> set[int]:
    return {i for i, ln in enumerate(lines) if ln[:1] in ("+", "-", "@") or ln.startswith("diff ")}


def plan(kind: str, disable: set[str], only: set[str] | None, budgeted: bool) -> list[str]:
    allowed = FOR_KIND.get(kind, FOR_KIND["text"]) | ({"truncate-middle"} if budgeted else set())
    if only is not None:
        allowed &= only
    return [t for t in ORDER if t in allowed and t not in disable]


def run_transform(name: str, text: str, ctx: Ctx, kind: str, max_tokens: int | None, tok: Callable[[str], int]) -> str:
    if name == "strip-ansi":
        return common.strip_ansi(text, ctx)
    if name == "normalize-whitespace":
        return common.normalize_whitespace(text, ctx)
    if name == "replace-blobs":
        return common.replace_blobs(text, ctx)
    if name == "fold-repeats":
        return log.fold_repeats(text, ctx)
    if name == "fold-templates":
        return log.fold_templates(text, ctx)
    if name == "collapse-lockfile-diff":
        return diff.collapse_lockfile_diff(text, ctx)
    if name == "collapse-diff-context":
        return diff.collapse_diff_context(text, ctx)
    if name == "sample-json-array":
        return jsonmod.sample_json_array(text, ctx)
    if name == "cap-search-per-file":
        return search.cap_search_per_file(text, ctx)
    if name == "truncate-middle" and max_tokens is not None:
        lines = text.split("\n")
        prot = diff_protected(lines) | protected_lines(lines, ctx.context) if kind == "diff" else None
        return common.truncate_middle(text, ctx, max_tokens, tok, prot)
    return text


def tokenizer(exact: bool) -> Callable[[str], int]:
    return lambda t: count(t, exact)[0]
