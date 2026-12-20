"""A marker names what was cut. With the store on it carries an id that `expand` turns back into the original."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from .store import Store

MARKER = re.compile(r"\[tc(?::([0-9a-f]{6,}))? ([^\]\n]*)\]")


@dataclass
class Marker:
    transform: str
    id: str | None
    text: str
    lines: int


@dataclass
class Ctx:
    store: Store | None = None
    context: int = 2
    markers: list[Marker] = field(default_factory=list)
    applied: dict[str, int] = field(default_factory=dict)

    def count(self, transform: str, n: int = 1) -> None:
        self.applied[transform] = self.applied.get(transform, 0) + n

    def mark(self, transform: str, original: str, label: str) -> str:
        """The marker text for a cut segment. The id is the first six hex digits of the original's SHA-256, shown only when the store keeps it."""
        sid = hashlib.sha256(original.encode("utf-8")).hexdigest()[:6]
        if self.store is not None:
            self.store.put(original)
            text = f"[tc:{sid} {label}]"
        else:
            text = f"[tc {label}]"
        self.markers.append(Marker(transform, sid if self.store is not None else None, text, original.count("\n") + 1))
        self.count(transform)
        return text


def parse(text: str) -> list[tuple[str | None, str]]:
    return [(m.group(1), m.group(2)) for m in MARKER.finditer(text)]
