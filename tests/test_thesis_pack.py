"""Thesis_Pack Metric_Cell verification (Requirement 15.3).
Parses the RMSE and MAE tables in docs/verified-results.md and compares every cell
with artifacts/json/metrics.json at the table's stated precision.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
import pytest
from pipeline.thesis import MODEL_LABELS, TARGET_LABELS
ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "docs" / "verified-results.md"
METRICS = ROOT / "artifacts" / "json" / "metrics.json"
TABLE_RE = re.compile(r"^## Table \d+\. (RMSE|MAE) by series and model", re.M)
def parse_tables(text: str) -> dict[str, dict[tuple[str, str], str]]:
    """Return {'rmse'|'mae': {(series label, model label): cell text}}."""
    out: dict[str, dict[tuple[str, str], str]] = {}
    matches = list(TABLE_RE.finditer(text))
    for m in matches:
        nxt = re.compile(r"^#{1,6} ", re.M).search(text, m.end())
        end = nxt.start() if nxt else len(text)
        rows = [ln for ln in text[m.end():end].splitlines() if ln.startswith("|")]
        header = [c.strip() for c in rows[0].strip("|").split("|")]
        cells: dict[tuple[str, str], str] = {}
        for ln in rows[2:]:
            parts = [c.strip() for c in ln.strip("|").split("|")]
            for model, cell in zip(header[1:], parts[1:]):
                cells[(parts[0], model)] = cell
        out[m.group(1).lower()] = cells
    return out
@pytest.fixture(scope="module")
def tables() -> dict[str, dict[tuple[str, str], str]]:
    assert PACK.is_file(), "docs/verified-results.md is missing"
    return parse_tables(PACK.read_text(encoding="utf-8"))
@pytest.fixture(scope="module")
def overall() -> dict:
    return json.loads(METRICS.read_text(encoding="utf-8"))["overall"]
def test_both_tables_present(tables):
    assert set(tables) == {"rmse", "mae"}
def test_every_metric_cell_matches_metrics_json(tables, overall):
    precision = json.loads((ROOT / "artifacts" / "json" / "methodology.json").read_text())["precision"]
    checked = 0
    for key in ("rmse", "mae"):
        for (series, model), cell in tables[key].items():
            assert re.fullmatch(rf"-?\d+\.\d{{{precision}}}", cell), f"{key} {series}/{model}: bad cell {cell!r}"
            target = next(t for t, lbl in TARGET_LABELS.items() if lbl == series)
            mname = next(m for m, lbl in MODEL_LABELS.items() if lbl == model)
            entry = overall[target][mname]
            assert entry["status"] == "ok"
            assert float(cell) == pytest.approx(round(entry[key], precision), abs=10 ** -(precision + 1)), (
                f"{key} {series}/{model}: table {cell} vs metrics.json {entry[key]}"
            )
            checked += 1
    assert checked > 0
def test_every_model_series_pair_appears_in_tables(tables, overall):
    for key in ("rmse", "mae"):
        for target, by_model in overall.items():
            for mname in by_model:
                pair = (TARGET_LABELS[target], MODEL_LABELS[mname])
                assert pair in tables[key], f"{key} table is missing {pair}"
        expected = sum(len(v) for v in overall.values())
        assert len(tables[key]) == expected
