"""token-compressor: cut tool output down for an LLM, with every cut marked and reversible."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from . import budget
from .detect import detect
from .markers import Ctx, Marker
from .store import Store
from .tokens import count

__version__ = "0.1.0"
__all__ = ["Marker", "Result", "Store", "compress", "detect"]


@dataclass
class Result:
    text: str
    tokens_before: int
    tokens_after: int
    estimated: bool
    kind: str
    applied: dict[str, int] = field(default_factory=dict)
    markers: list[Marker] = field(default_factory=list)
    over_budget: bool = False


def compress(
    text: str,
    kind: str = "auto",
    max_tokens: int | None = None,
    store: Store | bool | None = None,
    disable: Iterable[str] = (),
    only: Iterable[str] | None = None,
    context: int = 2,
    exact_tokens: bool = True,
) -> Result:
    """Compress `text`. Without `max_tokens` every transform for the kind runs; with it, least-lossy first until the text fits.

    `store=True` (or a Store) keeps each cut original so a marker id can be expanded. The same input always gives the same output.
    """
    k = detect(text) if kind == "auto" else kind
    before, estimated = count(text, exact_tokens)
    ctx = Ctx(store=Store() if store is True else (store or None), context=context)
    tok = budget.tokenizer(exact_tokens)
    names = budget.plan(k, set(disable), set(only) if only is not None else None, max_tokens is not None)
    out = text
    if max_tokens is None or before > max_tokens:
        for name in names:
            out = budget.run_transform(name, out, ctx, k, max_tokens, tok)
            if max_tokens is not None and tok(out) <= max_tokens:
                break
    after, estimated = count(out, exact_tokens)
    return Result(
        out, before, after, estimated, k, ctx.applied, ctx.markers, max_tokens is not None and after > max_tokens
    )
