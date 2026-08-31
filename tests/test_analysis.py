"""Tests for the inference machinery.

With six seasons the p-values are exact rather than approximate, which is the
whole reason permutation testing was chosen. That only helps if the enumeration
is right, so it is tested against cases whose answer is known by hand.
"""

from __future__ import annotations

from math import factorial

import numpy as np
import pytest

from src.analysis import (
    DISTRICT_DOMINANCE,
    PRE_COMMITTED,
    benjamini_hochberg,
    exact_permutation_p,
)


class TestExactPermutation:
    def test_enumerates_every_ordering(self) -> None:
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        y = np.array([2.0, 1.0, 4.0, 3.0, 6.0, 5.0])
        _, _, orderings = exact_permutation_p(x, y)
        assert orderings == factorial(6) == 720

    def test_perfect_correlation_gives_the_smallest_attainable_p(self) -> None:
        """Only the identity and its reverse reach |r| = 1, so p = 2/n!."""
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y = x * 3.0 + 1.0
        r, p, orderings = exact_permutation_p(x, y)
        assert r == pytest.approx(1.0)
        assert p == pytest.approx(2 / orderings)

    def test_p_value_is_a_probability(self) -> None:
        rng = np.random.default_rng(20260827)
        x = rng.normal(size=6)
        y = rng.normal(size=6)
        _, p, _ = exact_permutation_p(x, y)
        assert 0.0 < p <= 1.0

    def test_sign_of_r_does_not_change_the_two_sided_p(self) -> None:
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y = np.array([2.0, 4.0, 5.0, 4.0, 6.0])
        _, p_pos, _ = exact_permutation_p(x, y)
        _, p_neg, _ = exact_permutation_p(x, -y)
        assert p_pos == pytest.approx(p_neg)

    def test_refuses_to_enumerate_an_intractable_number(self) -> None:
        x = np.arange(12.0)
        with pytest.raises(ValueError, match="too many to enumerate"):
            exact_permutation_p(x, x.copy())

    def test_floor_is_documented_correctly(self) -> None:
        """The claim in the module docstring: 6 seasons floor at about 0.003."""
        assert 2 / factorial(6) == pytest.approx(0.00278, abs=1e-4)
        assert 2 / factorial(5) == pytest.approx(0.0167, abs=1e-3)


class TestBenjaminiHochberg:
    def test_leaves_a_single_p_value_alone(self) -> None:
        assert benjamini_hochberg(np.array([0.03]))[0] == pytest.approx(0.03)

    def test_is_monotone_in_the_input(self) -> None:
        raw = np.array([0.001, 0.01, 0.03, 0.2, 0.5])
        adjusted = benjamini_hochberg(raw)
        assert np.all(np.diff(adjusted) >= -1e-12)

    def test_never_reduces_a_p_value(self) -> None:
        raw = np.array([0.001, 0.02, 0.04, 0.3])
        assert np.all(benjamini_hochberg(raw) >= raw - 1e-12)

    def test_caps_at_one(self) -> None:
        assert np.all(benjamini_hochberg(np.array([0.6, 0.7, 0.9])) <= 1.0)

    def test_known_case(self) -> None:
        """Smallest of four at p = 0.01 becomes 0.01 * 4/1 = 0.04."""
        adjusted = benjamini_hochberg(np.array([0.01, 0.5, 0.6, 0.7]))
        assert adjusted[0] == pytest.approx(0.04)

    def test_thirty_eight_tests_at_p_equals_0_008_does_not_survive(self) -> None:
        """The actual situation: the best exploratory p was 0.008 out of 38."""
        p_values = np.concatenate([[0.008], np.linspace(0.02, 0.9, 37)])
        assert benjamini_hochberg(p_values)[0] > 0.05


class TestPreCommitment:
    def test_every_hypothesis_states_a_direction_and_a_mechanism(self) -> None:
        for hypothesis in PRE_COMMITTED:
            assert hypothesis.direction in {"positive", "negative"}
            assert hypothesis.mechanism.strip()

    def test_hypotheses_are_distinct(self) -> None:
        features = [h.feature for h in PRE_COMMITTED]
        assert len(features) == len(set(features))

    def test_district_dominance_threshold_is_explicit(self) -> None:
        assert 0.5 <= DISTRICT_DOMINANCE <= 0.9


class TestOffsetSensitivity:
    """The shift direction is the error-prone part: getting it backwards would
    test the wrong hypothesis and report a pass either way."""

    def test_offsets_include_both_directions_and_the_assumed_one(self) -> None:
        from src.offset_sensitivity import OFFSETS

        assert set(OFFSETS) == {-1, 0, 1}

    def test_offset_zero_leaves_the_pairing_unchanged(self) -> None:
        import pandas as pd
        from src.offset_sensitivity import _paired

        at_zero = _paired("SunGold", 0)
        panel = pd.read_parquet(
            __import__("src.offset_sensitivity", fromlist=["PROCESSED"]).PROCESSED
            / "analysis_panel.parquet"
        )
        seasons = panel[panel.has_outcome & (panel.variety == "SunGold")]
        assert set(at_zero.season_end_year) == set(seasons.season_end_year)

    def test_shifting_reduces_the_overlap_by_one_season(self) -> None:
        from src.offset_sensitivity import _paired

        base = len(_paired("SunGold", 0))
        assert len(_paired("SunGold", 1)) == base - 1
        assert len(_paired("SunGold", -1)) == base - 1
