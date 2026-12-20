"""token-compressor [FILE] [--kind K] [--store] [--max-tokens N] | expand ID | eval DIR | stats [FILE]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import Result, __version__, compress
from .store import AmbiguousId, Store

EXIT_OK, EXIT_USAGE, EXIT_NOT_FOUND, EXIT_OVER = 0, 2, 3, 4
KINDS = ("auto", "log", "diff", "json", "search", "text")


def read_input(path: str | None) -> str | None:
    if path:
        try:
            return Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            print(f"error: cannot read {path}: {error}", file=sys.stderr)
            return None
    if sys.stdin.isatty():
        print("error: give a FILE or pipe text in, for example: pytest 2>&1 | token-compressor", file=sys.stderr)
        return None
    return sys.stdin.read()


def summary(r: Result) -> str:
    saved = 100 * (1 - r.tokens_after / r.tokens_before) if r.tokens_before else 0.0
    est = " (estimated, bytes/4)" if r.estimated else ""
    ap = ", ".join(f"{k} ×{v}" for k, v in r.applied.items()) or "nothing applied"
    return f"kind {r.kind}: {r.tokens_before} -> {r.tokens_after} tokens{est}, saved {saved:.0f}%; {ap}"


def common(p: argparse.ArgumentParser) -> None:
    p.add_argument("file", nargs="?", help="a file to read (default: stdin); it is never modified")
    p.add_argument("--kind", choices=KINDS, default="auto")
    p.add_argument("--store", action="store_true", help="keep each cut original so marker ids can be expanded")
    p.add_argument("--store-dir", type=Path)
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--disable", default="", help="comma list of transforms to skip")
    p.add_argument("--context", type=int, default=2, help="lines kept around each error line")
    p.add_argument("--estimate", action="store_true", help="count with bytes/4 even if tiktoken is installed")


def cmd_compress(a: argparse.Namespace, stats: bool) -> int:
    text = read_input(a.file)
    if text is None:
        return EXIT_USAGE
    store = Store(a.store_dir) if a.store else None
    r = compress(
        text, a.kind, a.max_tokens, store, [x for x in a.disable.split(",") if x], None, a.context, not a.estimate
    )
    if stats:
        print(summary(r))
    else:
        sys.stdout.write(r.text if r.text.endswith("\n") or not text.endswith("\n") else r.text + "\n")
        print(summary(r), file=sys.stderr)
    if r.over_budget:
        print(
            f"warning: still {r.tokens_after} tokens, over --max-tokens {a.max_tokens} after every transform",
            file=sys.stderr,
        )
        return EXIT_OVER
    return EXIT_OK


def cmd_expand(a: argparse.Namespace) -> int:
    try:
        text = Store(a.store_dir).get(a.id.removeprefix("tc:"))
    except AmbiguousId as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    if text is None:
        print(f"error: no stored original for {a.id}; was it compressed with --store?", file=sys.stderr)
        return EXIT_NOT_FOUND
    sys.stdout.write(text)
    return EXIT_OK


def cmd_eval(a: argparse.Namespace) -> int:
    root = Path(a.dir)
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return EXIT_USAGE
    lost = total_facts = 0
    rows = []
    for f in sorted(root.iterdir()):
        facts = f.with_name(f.stem + ".facts.txt")
        if (
            f.suffix not in (".txt", ".log", ".diff", ".patch", ".json")
            or f.name.endswith(".facts.txt")
            or not facts.exists()
        ):
            continue
        r = compress(f.read_text(encoding="utf-8"), exact_tokens=False)
        wanted = [ln for ln in facts.read_text(encoding="utf-8").splitlines() if ln.strip()]
        missing = [w for w in wanted if w not in r.text]
        lost += len(missing)
        total_facts += len(wanted)
        saved = 100 * (1 - r.tokens_after / r.tokens_before) if r.tokens_before else 0
        rows.append(
            (f.name, r.kind, r.tokens_before, r.tokens_after, saved, len(wanted) - len(missing), len(wanted), missing)
        )
    if not rows:
        print(f"error: no fixtures with a .facts.txt in {root}", file=sys.stderr)
        return EXIT_USAGE
    print(f"{'fixture':<24} {'kind':<7} {'before':>7} {'after':>7} {'saved':>6}  facts kept")
    for n, k, b, af, s, ok, tot, missing in rows:
        print(f"{n:<24} {k:<7} {b:>7} {af:>7} {s:>5.0f}%  {ok}/{tot}")
        for m in missing:
            print(f"    LOST: {m}")
    print(f"facts kept: {total_facts - lost}/{total_facts}")
    return 1 if lost else EXIT_OK


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("expand", "eval", "stats"):
        cmd, rest = args[0], args[1:]
        p = argparse.ArgumentParser(prog=f"token-compressor {cmd}")
        if cmd == "expand":
            p.add_argument("id")
            p.add_argument("--store-dir", type=Path)
            return cmd_expand(p.parse_args(rest))
        if cmd == "eval":
            p.add_argument("dir")
            return cmd_eval(p.parse_args(rest))
        common(p)
        return cmd_compress(p.parse_args(rest), True)
    p = argparse.ArgumentParser(
        prog="token-compressor",
        description="Compress logs, diffs, JSON and search output for LLM context.",
        epilog="Also: expand ID | eval DIR | stats [FILE]. Exit codes: 0 ok, 2 usage, 3 marker id not found, 4 still over --max-tokens (output is still written).",
    )
    p.add_argument("--version", action="version", version=__version__)
    common(p)
    return cmd_compress(p.parse_args(args), False)


if __name__ == "__main__":
    raise SystemExit(main())
