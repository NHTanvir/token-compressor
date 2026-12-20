# token-compressor: compress logs, diffs, JSON and search output for LLM context, with every cut marked and reversible

```
pytest 2>&1 | token-compressor --kind log --store     # cut tool output before an agent reads it
token-compressor expand 7f3a1c                        # the exact original behind a marker
token-compressor stats build.log                      # what would be saved, without printing the text
token-compressor eval tests/fixtures                  # must-keep facts survive? tokens saved per fixture
```
```python
from token_compressor import compress

r = compress(text, kind="auto", max_tokens=4000, store=True)
r.text, r.tokens_before, r.tokens_after, r.applied, r.markers
```

- **Plain, switchable transforms:** `strip-ansi`, `normalize-whitespace`, `replace-blobs`, `fold-repeats`, `fold-templates`, `collapse-lockfile-diff`, `collapse-diff-context`, `sample-json-array`, `cap-search-per-file`, `truncate-middle` (last resort, only with `--max-tokens`). `--disable name,name` turns any off.
- **Every cut is marked, and reversible with `--store`:** `[tc:7f3a1c folded 214 lines like "GET /health 200"]`. The id is the first six hex digits of the original's SHA-256; the original is written to a content-addressed file (`~/.cache/token-compressor`, mode 0700/0600) and `expand ID` prints it from any process. Without `--store` the marker still says what was cut, but has no id.
- **Never drops the lines that matter:** error/warn/fail/panic/Traceback lines with context, `path:line` references, every `+`/`-` line and hunk header in a diff, and JSON array items with an error field or a status of 400 or more.
- **Measured by facts kept:** `eval` checks that the lines listed in `<name>.facts.txt` survive, and prints tokens saved per fixture.
- **Pipe-first and file-safe:** reads stdin or a file, writes stdout, never modifies a file. Output is deterministic. The token count is exact with the `tiktoken` extra, otherwise bytes/4 and labelled estimated.

Exit codes: 0 ok, 2 usage, 3 marker id not found, 4 still over `--max-tokens` (output is still written); `eval` exits 1 if any fact was lost.

## Limits

- Collapsed diffs read well but are no longer patches `git apply` accepts (hunk line counts are not rewritten).
- JSON output is re-serialised compactly; `strip-ansi` and `normalize-whitespace` are not marked or reversible (they remove colour codes and trailing blanks only).
- The bundled fixtures in `tests/fixtures` are synthetic, not recorded from real tools; the facts check shows they survive, not that real-world output behaves the same.
- No code compression, no abbreviation or ML compression, no chat-history compaction.

MIT licensed.
