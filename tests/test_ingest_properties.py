"""Property tests for UTC normalisation and deduplication in pipeline/ingest.py."""
from datetime import datetime, timedelta, timezone

import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.ingest import drop_duplicates, to_utc

# Offsets from -12:00 to +14:00 in whole minutes.
offsets = st.integers(min_value=-12 * 60, max_value=14 * 60).map(
    lambda m: timezone(timedelta(minutes=m))
)
aware_datetimes = st.builds(
    lambda naive, tz: naive.replace(microsecond=0, tzinfo=tz),
    st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2040, 1, 1)),
    offsets,
)


# Feature: v1, Property 1: UTC normalisation preserves instants
# **Validates: Requirements 2.1**
@settings(max_examples=200, deadline=None)
@given(st.lists(aware_datetimes, min_size=1, max_size=50))
def test_to_utc_preserves_instants_and_order(stamps):
    # Strings with explicit offsets, as they appear in source files.
    df = pd.DataFrame({"timestamp": [s.isoformat() for s in stamps], "v": range(len(stamps))})
    out = to_utc(df, "timestamp")

    assert str(out["timestamp"].dt.tz) == "UTC"
    expected = [pd.Timestamp(s).tz_convert("UTC") for s in stamps]
    assert list(out["timestamp"]) == expected
    # Same instants as the originals, in the same order.
    assert [t.timestamp() for t in out["timestamp"]] == [s.timestamp() for s in stamps]
    assert list(out["v"]) == list(df["v"])


# Feature: v1, Property 2: Deduplication yields unique timestamps and an exact count
# **Validates: Requirements 2.2, 2.3**
@settings(max_examples=200, deadline=None)
@given(
    st.lists(
        st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2020, 3, 1)),
        min_size=1,
        max_size=60,
    ),
    st.sampled_from(["first", "last"]),
)
def test_drop_duplicates_unique_exact_count_idempotent(stamps, rule):
    idx = pd.DatetimeIndex(stamps, tz="UTC", name="timestamp")
    df = pd.DataFrame({"v": range(len(stamps))}, index=idx)

    out, removed = drop_duplicates(df, rule)

    assert out.index.is_unique
    assert set(out.index) == set(df.index)
    assert removed == len(df) - df.index.nunique()
    assert len(out) == df.index.nunique()

    again, removed_again = drop_duplicates(out, rule)
    assert removed_again == 0
    pd.testing.assert_frame_equal(again, out)
