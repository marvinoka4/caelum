"""Property test: Thesis_Pack metric tables round trip (Requirements 14.2, 15.3).

Renders random metrics through pipeline/thesis.py with the real template, parses the
tables back with the Metric_Cell parser from test_thesis_pack.py, and compares cells
with the source values at the stated precision.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from hypothesis import given, settings, strategies as st

from pipeline.thesis import MODEL_LABELS, TARGET_LABELS, build_context, load_artifacts, render
from test_thesis_pack import parse_tables

ROOT = Path(__file__).resolve().parent.parent
ART = load_artifacts(ROOT / "artifacts" / "json")
MODELS = list(ART["methodology"]["models"]["names"])
TARGETS = list(ART["methodology"]["models"]["targets"])

value = st.floats(min_value=0, max_value=1e6, allow_nan=False, allow_infinity=False)


@st.composite
def metrics_and_precision(draw):
    precision = draw(st.integers(min_value=1, max_value=6))
    overall = {}
    for t in TARGETS:
        overall[t] = {}
        for i, m in enumerate(MODELS):
            # The first model always succeeds so every target has a best model.
            if i > 0 and draw(st.booleans()) and draw(st.booleans()):
                overall[t][m] = {"status": "failed"}
            else:
                overall[t][m] = {"status": "ok", "rmse": draw(value), "mae": draw(value), "n": 30}
    return overall, precision


# Feature: v1, Property 21: Thesis tables round trip
# **Validates: Requirements 14.2, 15.3**
@settings(max_examples=100, deadline=None)
@given(metrics_and_precision())
def test_thesis_tables_round_trip(data):
    overall, precision = data
    art = copy.deepcopy(ART)
    art["metrics"] = {"overall": overall, "failures": []}
    art["methodology"]["precision"] = precision
    ctx = build_context(art, ROOT / "pipeline", ROOT / "artifacts" / "charts")
    tables = parse_tables(render(ctx))

    assert set(tables) == {"rmse", "mae"}
    for key in ("rmse", "mae"):
        assert len(tables[key]) == len(TARGETS) * len(MODELS)
        for t in TARGETS:
            for m in MODELS:
                cell = tables[key][(TARGET_LABELS[t], MODEL_LABELS[m])]
                entry = overall[t][m]
                if entry["status"] != "ok":
                    assert cell == entry["status"]
                else:
                    assert cell == f"{entry[key]:.{precision}f}"
                    assert abs(float(cell) - entry[key]) <= 0.5 * 10 ** -precision + 1e-9
