"""Tests for variety-level returns extraction.

The column-selection test is the one that matters. Zespri interleaves a February
Forecast column between the two Final columns, so an off-by-one here substitutes
a forecast for an actual: silently, and with a plausible-looking value.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.varieties import (
    FRESHFACTS_COLUMNS,
    IMMATURE_VARIETIES,
    VARIETY_LINE,
    ZESPRI_COLUMNS,
    _canonical_variety,
    _money,
    derive_yield,
    season_end_year,
)
from src.varieties import MONEY


class TestSeasonLabels:
    @pytest.mark.parametrize(
        "label,expected",
        [("2024/25", 2025), ("2021/22", 2022), ("2009/10", 2010), ("1999/00", 2000)],
    )
    def test_parses(self, label: str, expected: int) -> None:
        assert season_end_year(label) == expected

    def test_rejects_non_season(self) -> None:
        with pytest.raises(ValueError):
            season_end_year("Zespri Green")


class TestVarietyNames:
    def test_green14_and_sweet_green_are_the_same_pool(self) -> None:
        """Zespri prints the cultivar code, Fresh Facts the marketing name."""
        assert _canonical_variety("Zespri Green14") == "Sweet Green"
        assert _canonical_variety("Zespri Sweet Green") == "Sweet Green"

    def test_kiwifruit_suffix_is_optional(self) -> None:
        assert _canonical_variety("Zespri SunGold Kiwifruit") == "SunGold"
        assert _canonical_variety("Zespri SunGold") == "SunGold"

    def test_unknown_returns_none_rather_than_guessing(self) -> None:
        assert _canonical_variety("Zespri Purple") is None


class TestZespriColumnSelection:
    """The six-column layout, from the 2025 report page 18 header:

        2024/25 Final | 2024/25 Feb Forecast | 2023/24 Final   (per tray)
        2024/25 Final | 2024/25 Feb Forecast | 2023/24 Final   (per hectare)
    """

    LINE = "Zespri SunGold Kiwifruit $11.81 $11.59 $12.92 $170,933 $167,670 $146,987"

    def test_line_parses(self) -> None:
        match = VARIETY_LINE.match(self.LINE)
        assert match is not None
        assert _canonical_variety(match.group(1)) == "SunGold"
        assert len(_money(MONEY.findall(match.group(2)))) == 6

    def test_final_columns_are_selected_not_forecast(self) -> None:
        values = _money(MONEY.findall(VARIETY_LINE.match(self.LINE).group(2)))
        picked = {(offset, metric): values[i] for i, offset, metric in ZESPRI_COLUMNS}

        assert picked[(0, "ogr_per_tray")] == 11.81      # 2024/25 Final
        assert picked[(-1, "ogr_per_tray")] == 12.92     # 2023/24 Final
        assert picked[(0, "ogr_per_ha")] == 170933.0     # 2024/25 Final
        assert picked[(-1, "ogr_per_ha")] == 146987.0    # 2023/24 Final

        # The February Forecast values must never appear.
        assert 11.59 not in picked.values()
        assert 167670.0 not in picked.values()

    def test_freshfacts_four_column_layout_ascends(self) -> None:
        line = "Zespri Green $9.55 $8.36 $65,717 $89,783"  # 2023/24, 2024/25
        values = _money(MONEY.findall(VARIETY_LINE.match(line).group(2)))
        picked = {(offset, metric): values[i] for i, offset, metric in FRESHFACTS_COLUMNS}
        assert picked[(-1, "ogr_per_tray")] == 9.55
        assert picked[(0, "ogr_per_tray")] == 8.36
        assert picked[(-1, "ogr_per_ha")] == 65717.0
        assert picked[(0, "ogr_per_ha")] == 89783.0

    def test_footnote_letter_does_not_corrupt_the_value(self) -> None:
        """Fresh Facts 2025 prints '$18.87a' with a footnote marker attached."""
        assert _money(MONEY.findall("$18.87a $17.00")) == [18.87, 17.00]


class TestDeriveYield:
    def _long(self, per_ha: float, per_tray: float, sources: list[str]) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {"source": s, "page": 1, "variety": "Green", "season_end_year": 2025,
                 "metric": m, "value": v}
                for s in sources
                for m, v in (("ogr_per_ha", per_ha), ("ogr_per_tray", per_tray))
            ]
        )

    def test_yield_is_returns_per_hectare_over_returns_per_tray(self) -> None:
        wide, _ = derive_yield(self._long(89783.0, 8.36, ["zespri_2025"]))
        assert wide.iloc[0].yield_trays_per_ha == pytest.approx(10740, abs=1)

    def test_zespri_wins_when_publishers_disagree(self) -> None:
        """Not the median; that only gave the right answer by accident."""
        long = pd.concat(
            [
                self._long(56086.0, 8.0, ["zespri_2024"]),
                self._long(56068.0, 8.0, ["freshfacts_2025"]),
            ]
        )
        wide, spread = derive_yield(long)
        assert wide.iloc[0].ogr_per_ha == 56086.0
        assert spread[spread.metric == "ogr_per_ha"].iloc[0].disagrees

    def test_a_lone_freshfacts_value_is_still_used(self) -> None:
        wide, _ = derive_yield(self._long(56068.0, 8.0, ["freshfacts_2025"]))
        assert wide.iloc[0].ogr_per_ha == 56068.0

    def test_immature_varieties_are_flagged_not_dropped(self) -> None:
        long = pd.DataFrame(
            [
                {"source": "zespri_2025", "page": 1, "variety": v,
                 "season_end_year": 2025, "metric": m, "value": val}
                for v in ("Green", "RubyRed")
                for m, val in (("ogr_per_ha", 72744.0), ("ogr_per_tray", 17.0))
            ]
        )
        wide, _ = derive_yield(long)
        assert set(wide.variety) == {"Green", "RubyRed"}  # nothing dropped
        flags = dict(zip(wide.variety, wide.climate_interpretable))
        assert flags["Green"] is True or flags["Green"]
        assert not flags["RubyRed"]
        assert "RubyRed" in IMMATURE_VARIETIES
