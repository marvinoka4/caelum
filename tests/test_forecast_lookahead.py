"""Property test for leak-free features and train-only imputer fitting.

Feature: v1, Property 13: No lookahead
**Validates: Requirements 6.3, 6.4**
"""
import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from pipeline.forecast import FeatureImputer, make_features

LAGS = (1, 2, 7, 14)

_value = st.floats(min_value=0, max_value=1000, allow_nan=False, allow_infinity=False)
_maybe = st.one_of(_value, st.just(float("nan")))


@st.composite
def series_and_cut(draw):
    n = draw(st.integers(min_value=30, max_value=120))
    start = draw(st.dates(min_value=pd.Timestamp("2015-01-01").date(),
                          max_value=pd.Timestamp("2024-01-01").date()))
    vals = draw(st.lists(_maybe, min_size=n, max_size=n))
    cut = draw(st.integers(min_value=1, max_value=n - 1))
    new = draw(st.lists(_maybe, min_size=n - cut, max_size=n - cut))
    idx = pd.date_range(pd.Timestamp(start), periods=n, freq="D")
    return pd.Series(vals, index=idx, name="y"), cut, new


# Feature: v1, Property 13: No lookahead
@settings(max_examples=100, deadline=None)
@given(series_and_cut())
def test_features_before_and_at_t_ignore_values_at_or_after_t(data):
    s, cut, new = data
    s2 = s.copy()
    s2.iloc[cut:] = new  # perturb values at or after t = index[cut]
    f1 = make_features(s, LAGS)
    f2 = make_features(s2, LAGS)
    # Feature row at t and every earlier row are unchanged.
    pd.testing.assert_frame_equal(f1.iloc[: cut + 1], f2.iloc[: cut + 1])


# Feature: v1, Property 13: No lookahead
@settings(max_examples=100, deadline=None)
@given(series_and_cut())
def test_imputer_parameters_depend_on_train_only(data):
    s, cut, new = data
    s2 = s.copy()
    s2.iloc[cut:] = new  # change validation/test values only
    train_end = s.index[cut - 1]

    def fitted(series):
        feats = make_features(series, LAGS)
        return FeatureImputer().fit(feats[feats.index <= train_end]).medians_

    pd.testing.assert_series_equal(fitted(s), fitted(s2))


# Feature: v1, Property 13: No lookahead
@settings(max_examples=100, deadline=None)
@given(series_and_cut())
def test_transform_does_not_refit(data):
    s, cut, new = data
    feats = make_features(s, LAGS)
    train = feats.iloc[:cut]
    imp = FeatureImputer().fit(train)
    before = imp.medians_.copy()
    imp.transform(feats.iloc[cut:] * 3.0 + 1.0)
    pd.testing.assert_series_equal(before, imp.medians_)
    assert not np.isnan(imp.transform(feats).to_numpy(dtype=float)).any()
