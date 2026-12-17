"""Property test for run-specific values in exported artefacts.

Feature: v1, Property 19: Artefacts contain no run-specific values
**Validates: Requirements 8.8**
"""
import re
import tempfile
from dataclasses import replace
from datetime import date
from pathlib import Path

from hypothesis import given, settings, strategies as st

from pipeline.config import DEFAULT_CONFIG
from pipeline.export import build_methodology, dump_json, library_versions

ISO_TS = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
ABS_PATH = re.compile(r'(?:"|\s)(?:/(?:Users|Volumes|home|tmp|var|private|etc|opt|mnt)\b|[A-Za-z]:[\\/])')

name_st = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_", min_size=6, max_size=16)
count_st = st.integers(min_value=0, max_value=10_000)
date_st = st.dates(min_value=date(2011, 1, 1), max_value=date(2026, 12, 31)).map(lambda d: d.isoformat())


@st.composite
def audits(draw):
    series = ["wind", "solar", "hydro"]
    return {
        "duplicate_rule": draw(st.sampled_from(["first", "last"])),
        "sources": {
            k: {"duplicates_removed": draw(count_st), "interval": draw(st.sampled_from(["30min", "5min"])),
                "rows": draw(count_st)}
            for k in ("generation", "demand")
        },
        "imputed": {s: {"count": draw(count_st)} for s in series},
        "outliers": {s: draw(count_st) for s in series},
        "first_valid": {s: draw(date_st) for s in series},
        "daily": {"rows": draw(count_st), "first_date": draw(date_st), "last_date": draw(date_st)},
        "monthly": {"rows": draw(count_st)},
    }


@settings(max_examples=100, deadline=None)
@given(audit=audits(), gen_name=name_st, neso_name=name_st, dir_name=name_st, seed=st.integers(0, 10_000))
def test_artefacts_have_no_run_specific_values(audit, gen_name, neso_name, dir_name, seed):
    """Feature: v1, Property 19: Artefacts contain no run-specific values"""
    with tempfile.TemporaryDirectory(prefix=f"caelum_{dir_name}_") as tmp:
        root = Path(tmp)
        gen = root / f"gen_{gen_name}.csv"
        neso = root / f"neso_{neso_name}.csv"
        gen.write_text("a,b\n1,2\n")
        neso.write_text("a,b\n3,4\n")
        (root / "csv").mkdir()
        (root / "csv" / "daily_dataset.csv").write_text("d\n1\n")
        (root / "csv" / "monthly_dataset.csv").write_text("m\n1\n")
        cfg = replace(DEFAULT_CONFIG, gen_csv=gen, neso_csv=neso, artifacts_dir=root, seed=seed)

        meth = build_methodology(cfg, audit, library_versions())
        out = root / "methodology.json"
        dump_json(meth, out)
        text = out.read_text(encoding="utf-8")

        assert not ISO_TS.search(text)
        assert not ABS_PATH.search(text)
        for forbidden in (tmp, str(root), gen.name, neso.name, f"gen_{gen_name}", f"neso_{neso_name}",
                          "gridwatch", "demanddataupdate", ".csv"):
            assert forbidden not in text
