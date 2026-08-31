"""Tests for the climate feature build.

The sine-interpolation tests matter most: chill hours are the one feature built
on an estimate rather than a reading, and its error budget is what limits how any
chill finding may be worded (see docs/DECISIONS.md, 2026-08-27).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.features import (
    CHILL_THRESHOLD_C,
    GDD_BASE_C,
    HOUR_MAX,
    HOUR_MIN,
    FeatureSpec,
    build_features,
    chill_hours,
    hourly_from_daily,
    longest_dry_spell,
)


class TestHourlyFromDaily:
    def test_returns_24_hours_per_day(self) -> None:
        out = hourly_from_daily(np.array([5.0, 2.0]), np.array([15.0, 12.0]))
        assert out.shape == (2, 24)

    def test_extremes_land_on_the_stated_hours(self) -> None:
        out = hourly_from_daily(np.array([5.0]), np.array([15.0]))[0]
        assert out.argmin() == HOUR_MIN
        assert out.argmax() == HOUR_MAX
        assert out[HOUR_MIN] == pytest.approx(5.0)
        assert out[HOUR_MAX] == pytest.approx(15.0)

    def test_stays_inside_the_daily_range(self) -> None:
        out = hourly_from_daily(np.array([-2.0]), np.array([9.0]))[0]
        assert out.min() >= -2.0 - 1e-9
        assert out.max() <= 9.0 + 1e-9

    def test_daily_mean_is_preserved_approximately(self) -> None:
        out = hourly_from_daily(np.array([4.0]), np.array([16.0]))[0]
        assert out.mean() == pytest.approx(10.0, abs=1.0)


class TestChillHours:
    def test_a_day_entirely_below_threshold_scores_24(self) -> None:
        assert chill_hours(np.array([0.0]), np.array([5.0]), CHILL_THRESHOLD_C)[0] == 24

    def test_a_day_entirely_above_threshold_scores_zero(self) -> None:
        assert chill_hours(np.array([12.0]), np.array([22.0]), CHILL_THRESHOLD_C)[0] == 0

    def test_a_straddling_day_scores_between(self) -> None:
        hours = chill_hours(np.array([2.0]), np.array([14.0]), CHILL_THRESHOLD_C)[0]
        assert 0 < hours < 24

    def test_threshold_is_inclusive(self) -> None:
        """Weinberger counts hours *at or below* 7.2 C."""
        exactly = chill_hours(
            np.array([CHILL_THRESHOLD_C]), np.array([CHILL_THRESHOLD_C]),
            CHILL_THRESHOLD_C,
        )[0]
        assert exactly == 24

    def test_colder_days_never_score_less(self) -> None:
        warm = chill_hours(np.array([6.0]), np.array([16.0]), CHILL_THRESHOLD_C)[0]
        cold = chill_hours(np.array([1.0]), np.array([11.0]), CHILL_THRESHOLD_C)[0]
        assert cold >= warm


class TestLongestDrySpell:
    def test_counts_the_longest_run_not_the_last(self) -> None:
        rain = pd.Series([0, 0, 0, 5, 0, 0, 10, 0])
        assert longest_dry_spell(rain, dry_day_mm=1.0) == 3

    def test_all_dry(self) -> None:
        assert longest_dry_spell(pd.Series([0.0] * 7), dry_day_mm=1.0) == 7

    def test_all_wet(self) -> None:
        assert longest_dry_spell(pd.Series([5.0] * 7), dry_day_mm=1.0) == 0

    def test_trace_rain_still_counts_as_dry(self) -> None:
        """Reanalysis emits many trace days a gauge would record as nil."""
        assert longest_dry_spell(pd.Series([0.2, 0.4, 0.1]), dry_day_mm=1.0) == 3


class TestBuildFeatures:
    def _daily(self, place: str = "Test", days: int = 800) -> pd.DataFrame:
        dates = pd.date_range("2014-06-01", periods=days, freq="D")
        doy = dates.dayofyear.to_numpy()
        # Southern-hemisphere seasonality: warm in January, cool in July.
        seasonal = 10.0 + 6.0 * np.cos(2 * np.pi * (doy - 15) / 365.25)
        return pd.DataFrame(
            {
                "date": dates,
                "place": place,
                "source": "open_meteo_era5",
                "tmin_c": seasonal - 4.0,
                "tmax_c": seasonal + 6.0,
                "rain_mm": 0.0,
                "sunshine_hours": 6.0,
                "soil_temp_c": seasonal,
            }
        )

    def test_produces_four_phases_plus_whole_season(self) -> None:
        features = build_features(self._daily())
        assert set(features.phase) == {
            "winter_chill", "budbreak_flowering", "fruit_fill", "harvest", "whole_season",
        }

    def test_whole_season_gdd_equals_the_sum_of_its_phases(self) -> None:
        features = build_features(self._daily())
        season = features.season_end_year.iloc[0]
        rows = features[features.season_end_year == season]
        phases_gdd = rows[rows.phase != "whole_season"].gdd.sum()
        whole = rows[rows.phase == "whole_season"].gdd.iloc[0]
        assert whole == pytest.approx(phases_gdd, rel=1e-9)

    def test_chill_falls_in_winter_not_in_fruit_fill(self) -> None:
        features = build_features(self._daily())
        by_phase = features.groupby("phase").chill_hours.sum()
        assert by_phase["winter_chill"] > by_phase["fruit_fill"]

    def test_incomplete_seasons_are_excluded_not_truncated(self) -> None:
        """A short window would read as a cool season rather than a missing one."""
        features = build_features(self._daily(days=200))
        assert features.empty or features.complete.all()

    def test_spec_parameters_are_recorded_on_every_row(self) -> None:
        features = build_features(self._daily(), FeatureSpec(gdd_base=8.0))
        assert (features.gdd_base_c == 8.0).all()
        assert (features.chill_threshold_c == CHILL_THRESHOLD_C).all()

    def test_a_lower_gdd_base_never_lowers_gdd(self) -> None:
        daily = self._daily()
        high = build_features(daily, FeatureSpec(gdd_base=GDD_BASE_C)).gdd.sum()
        low = build_features(daily, FeatureSpec(gdd_base=GDD_BASE_C - 3)).gdd.sum()
        assert low >= high
