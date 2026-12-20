import json

import pytest

from token_compressor import Store, compress
from token_compressor.detect import detect
from token_compressor.markers import parse
from token_compressor.store import AmbiguousId


def test_identical_lines_folded_with_count():
    r = compress("\n".join(["same"] * 50 + ["end"]), kind="log", exact_tokens=False)
    assert r.text.splitlines()[0] == "same" and "×50 identical" in r.text and r.tokens_after < r.tokens_before


def test_template_fold_keeps_first_and_last_example():
    lines = [f"2026-01-01T00:00:{i:02d}Z job {i} done in {i * 3}ms" for i in range(30)]
    out = compress("\n".join(lines), kind="log", exact_tokens=False).text.splitlines()
    assert out[0] == lines[0] and out[-1] == lines[-1] and "folded 28 lines" in out[1]


def test_error_lines_and_context_always_kept():
    lines = (
        [f"step {i} ok" for i in range(40)]
        + ["ERROR db exploded at pool.py:88", "after1", "after2"]
        + [f"step {i} ok" for i in range(40, 80)]
    )
    r = compress("\n".join(lines), kind="log", max_tokens=60, exact_tokens=False)
    assert "ERROR db exploded at pool.py:88" in r.text and "after1" in r.text


def test_diff_keeps_all_changed_lines_and_hunk_headers():
    body = (
        ["diff --git a/x.py b/x.py", "--- a/x.py", "+++ b/x.py", "@@ -1,40 +1,41 @@"]
        + [f" c{i}" for i in range(15)]
        + ["-old", "+new", "+extra"]
        + [f" d{i}" for i in range(15)]
    )
    r = compress("\n".join(body), kind="diff", exact_tokens=False)
    for must in ("-old", "+new", "+extra", "@@ -1,40 +1,41 @@"):
        assert must in r.text.splitlines()
    assert "unchanged lines" in r.text


def test_lockfile_diff_collapsed_to_summary():
    body = [
        "diff --git a/package-lock.json b/package-lock.json",
        "--- a/package-lock.json",
        "+++ b/package-lock.json",
        "@@ -1 +1 @@",
    ] + ["-a", "+b"] * 20
    r = compress("\n".join(body), kind="diff", exact_tokens=False)
    assert "lockfile diff: +20 −20 lines" in r.text and len(r.text.splitlines()) == 2


def test_json_sampling_keeps_error_items_and_schema():
    items = [{"id": i, "status": 200} for i in range(60)]
    items[33] = {"id": 33, "status": 503, "error": "upstream"}
    out = json.loads(compress(json.dumps(items), kind="json", exact_tokens=False).text)
    assert any(i.get("id") == 33 for i in out if isinstance(i, dict))
    meta = next(i for i in out if "_tc" in i)
    assert meta["omitted"] == 53 and meta["schema"]["status"] == "int"


def test_search_output_capped_per_file_with_counts():
    lines = [f"a/f.py:{i}:hit" for i in range(1, 21)] + [f"b/g.py:{i}:hit" for i in range(1, 4)]
    r = compress("\n".join(lines), kind="search", exact_tokens=False)
    assert "15 more matches in a/f.py" in r.text and r.text.count("b/g.py") == 3


def test_base64_blob_replaced_with_size_and_hash():
    blob = "A" * 400
    r = compress(f"before {blob} after", kind="text", exact_tokens=False)
    assert blob not in r.text and "blob 400 chars sha256:" in r.text


def test_expand_returns_exact_original_from_store(tmp_path):
    st = Store(tmp_path)
    original = "\n".join(["boom"] * 12)
    r = compress(original + "\nend", kind="log", store=st, exact_tokens=False)
    ident = parse(r.text)[0][0]
    assert ident and st.get(ident) == "\n".join(["boom"] * 11)
    assert st.get("0" * 8) is None


def test_ambiguous_prefix_is_reported(tmp_path):
    st = Store(tmp_path)
    (tmp_path / ("abcdef" + "1" * 58 + ".txt")).write_text("x")
    (tmp_path / ("abcdef" + "2" * 58 + ".txt")).write_text("y")
    with pytest.raises(AmbiguousId):
        st.get("abcdef")
    assert st.get("abcdef1") == "x"


def test_no_store_means_no_id_in_marker():
    assert "[tc:" not in compress("\n".join(["x"] * 10), kind="log", exact_tokens=False).text


def test_budget_applies_least_lossy_first_and_stops_early():
    text = "\n".join(["same"] * 30 + [f"row {i} value {i * 7}" for i in range(30)])
    full = compress(text, kind="log", exact_tokens=False)
    r = compress(text, kind="log", max_tokens=full.tokens_before - 5, exact_tokens=False)
    assert "fold-repeats" in r.applied and "truncate-middle" not in r.applied and "fold-templates" not in r.applied


def test_same_input_same_output_and_input_untouched():
    t = "\n".join(f"x {i}" for i in range(40)) + "\n" + "\n".join(["dup"] * 9)
    a, b = compress(t, exact_tokens=False), compress(t, exact_tokens=False)
    assert a.text == b.text and t.endswith("dup")


def test_detect_kinds():
    assert detect("diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b") == "diff"
    assert detect('[{"a":1}]') == "json"
    assert detect("2026-12-14T10:00:00Z INFO x\n" * 12) == "log"
    assert detect("src/a.py:1:x\nsrc/a.py:2:y\nsrc/b.py:3:z") == "search"
    assert detect("hello") == "text"


def test_over_budget_flag_when_nothing_more_can_go():
    r = compress("short line", kind="text", max_tokens=1, exact_tokens=False)
    assert r.over_budget is True
