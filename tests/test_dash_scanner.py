"""Property test for the dash scanner (pipeline.thesis.DASH_RE)."""
from hypothesis import given, settings, strategies as st

from pipeline.thesis import DASH_RE

DASHES = ("\u2013", "\u2014")


# Feature: v1, Property 20: Dash scanner detects every dash character
# **Validates: Requirements 9.6, 13.8, 14.7**
@settings(max_examples=200)
@given(st.text())
def test_scanner_flags_iff_dash_present(text):
    expected = any(d in text for d in DASHES)
    assert (DASH_RE.search(text) is not None) == expected


# Feature: v1, Property 20: Dash scanner detects every dash character
# **Validates: Requirements 9.6, 13.8, 14.7**
@settings(max_examples=200)
@given(st.text(alphabet=st.characters(blacklist_characters=DASHES)),
       st.sampled_from(DASHES),
       st.text(alphabet=st.characters(blacklist_characters=DASHES)))
def test_scanner_detects_injected_dash_at_position(prefix, dash, suffix):
    m = DASH_RE.search(prefix + dash + suffix)
    assert m is not None and m.start() == len(prefix)
