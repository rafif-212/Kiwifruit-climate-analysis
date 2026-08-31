"""Tests for the two join keys: region and season.

The season offset test is the important one here. If the harvest-to-season
alignment is wrong by a year, every climate association downstream is meaningless
while still looking entirely plausible, so the assumption is pinned to the
evidence that supports it.
"""

from __future__ import annotations

from datetime import date

import pytest

from src import seasons
from src.regions import (
    CANONICAL_REGIONS,
    UnmappedRegion,
    is_known,
    points_in_region,
    primary_points,
    region_of_point,
    sensitivity_points,
    to_canonical,
)


class TestRegionMapping:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("Bay of Plenty", "Bay of Plenty"),
            ("bay of plenty", "Bay of Plenty"),
            ("BAY OF PLENTY REGION", "Bay of Plenty"),
            ("Bay of Plenty/Te Moana-a-Toi", "Bay of Plenty"),
            ("Te Moana-a-Toi", "Bay of Plenty"),
            ("BOP", "Bay of Plenty"),
            ("Hawkes Bay", "Hawke's Bay"),
            ("Hawke's Bay", "Hawke's Bay"),
            ("Hawke’s Bay", "Hawke's Bay"),          # curly apostrophe
            ("Manawatu-Wanganui", "Manawatū-Whanganui"),
            ("Manawatū-Whanganui", "Manawatū-Whanganui"),  # macron
            ("Northland/Te Tai Tokerau", "Northland"),
            ("Central Otago", "Otago"),
            ("  Waikato  ", "Waikato"),
        ],
    )
    def test_variants_resolve(self, raw: str, expected: str) -> None:
        assert to_canonical(raw) == expected

    def test_every_canonical_name_resolves_to_itself(self) -> None:
        for name in CANONICAL_REGIONS:
            assert to_canonical(name) == name

    @pytest.mark.parametrize("raw", ["Atlantis", "", "   ", "Bay of Plentyy", None])
    def test_unknown_regions_raise(self, raw) -> None:
        """A pass-through here becomes a silent row loss at the next join."""
        with pytest.raises(UnmappedRegion):
            to_canonical(raw)

    def test_is_known_does_not_raise(self) -> None:
        assert is_known("Bay of Plenty")
        assert not is_known("Atlantis")


class TestClimatePoints:
    def test_point_to_region(self) -> None:
        assert region_of_point("Te Puke") == "Bay of Plenty"
        assert region_of_point("Cromwell") == "Otago"

    def test_unknown_point_raises(self) -> None:
        with pytest.raises(UnmappedRegion):
            region_of_point("Wellington")

    def test_primary_covers_all_six_bay_of_plenty_districts(self) -> None:
        """One climate point per district Zespri reports production for.

        Outcome and climate meet at the same grain here, rather than one being
        aggregated up to the other.
        """
        assert primary_points() == (
            "Katikati", "Opotiki", "Tauranga", "Te Puke", "Waihi", "Whakatane",
        )

    def test_every_bop_district_has_a_climate_point(self) -> None:
        from src.regions import BOP_DISTRICTS

        assert set(BOP_DISTRICTS.values()) == set(primary_points())

    def test_zespri_district_spellings_fold_to_the_climate_point_names(self) -> None:
        from src.regions import to_district

        assert to_district("Ōpōtiki") == "Opotiki"
        assert to_district("Waihī") == "Waihi"
        assert to_district("Whakatāne") == "Whakatane"
        assert to_district("Northland") is None

    def test_zespri_aggregates_are_not_forced_onto_a_council(self) -> None:
        from src.regions import is_zespri_aggregate

        assert is_zespri_aggregate("Lower North Island")
        assert is_zespri_aggregate("South Island")
        assert not is_zespri_aggregate("Bay of Plenty")

    def test_sensitivity_excludes_non_kiwifruit_regions(self) -> None:
        points = sensitivity_points()
        assert "Te Puke" in points and "Kerikeri" in points
        # Canterbury, Otago, Marlborough and Tasman grow effectively no kiwifruit.
        for excluded in ("Christchurch", "Cromwell", "Blenheim", "Motueka"):
            assert excluded not in points

    def test_points_in_region_accepts_variants(self) -> None:
        assert points_in_region("BOP") == points_in_region("Bay of Plenty")


class TestSeasonAlignment:
    def test_harvest_is_the_year_before_the_season_label(self) -> None:
        """Season 2024 is the crop picked in autumn 2023: the Gabrielle season.

        Anchored on Zespri's own narrative: the 2023/24 report cites "difficult
        growing conditions" and season 2024 yield is 9,469 trays/ha, the lowest
        in the series. Cyclone Gabrielle struck in February 2023, inside the
        fruit-fill window this alignment assigns to season 2024.
        """
        assert seasons.harvest_year(2024) == 2023

        fill = next(p for p in seasons.phases(2024) if p.name == "fruit_fill")
        assert fill.contains(date(2023, 2, 14))  # Cyclone Gabrielle

    def test_window_opens_a_full_winter_before_budbreak(self) -> None:
        start, end = seasons.growing_season_window(2024)
        assert start == date(2022, 6, 1)
        assert end == date(2023, 6, 30)

    def test_phases_are_contiguous_and_cover_the_window(self) -> None:
        start, end = seasons.growing_season_window(2025)
        phases = seasons.phases(2025)
        assert phases[0].start == start
        assert phases[-1].end == end
        for earlier, later in zip(phases, phases[1:]):
            assert (later.start - earlier.end).days == 1

    def test_winter_chill_precedes_budbreak(self) -> None:
        chill, budbreak = seasons.phases(2025)[:2]
        assert chill.name == "winter_chill"
        assert chill.end < budbreak.start

    def test_date_to_seasons_round_trips(self) -> None:
        for season in (2016, 2020, 2025):
            start, end = seasons.growing_season_window(season)
            assert season in seasons.date_to_seasons(start)
            assert season in seasons.date_to_seasons(end)

    def test_windows_overlap_by_exactly_one_month(self) -> None:
        """A 13-month window with seasons 12 months apart overlaps in June.

        June is both the tail of one season's harvest and the start of the next
        season's winter chill. Both are agronomically true, so a June date
        belongs to two seasons and the API says so rather than picking one.
        """
        prev_start, prev_end = seasons.growing_season_window(2024)
        next_start, _ = seasons.growing_season_window(2025)
        assert next_start == date(2023, 6, 1)
        assert prev_end == date(2023, 6, 30)
        assert next_start <= prev_end  # overlap, not a gap

        june = seasons.date_to_seasons(date(2023, 6, 15))
        assert june == (2024, 2025)

    def test_non_june_dates_belong_to_exactly_one_season(self) -> None:
        for day in (date(2023, 2, 14), date(2022, 7, 1), date(2023, 4, 1)):
            assert len(seasons.date_to_seasons(day)) == 1

    def test_date_to_phases(self) -> None:
        assert seasons.date_to_phases(date(2023, 2, 14)) == ((2024, "fruit_fill"),)
        assert seasons.date_to_phases(date(2022, 7, 1)) == ((2024, "winter_chill"),)
        # June sits in two seasons, in different phases of each.
        assert seasons.date_to_phases(date(2023, 6, 15)) == (
            (2024, "harvest"),
            (2025, "winter_chill"),
        )

    def test_shift_seasons_supports_re_running_under_a_different_offset(self) -> None:
        assert seasons.shift_seasons(2024, -1) == 2023
        assert seasons.shift_seasons(2024, +1) == 2025

    def test_seasons_covered_excludes_partial_windows(self) -> None:
        """Our reanalysis starts 2014-06-01, exactly the season 2016 window."""
        covered = seasons.seasons_covered(date(2014, 6, 1), date(2026, 8, 20))
        assert covered[0] == 2016
        assert 2025 in covered
        # A range one day short of the season 2016 window must exclude it.
        assert 2016 not in seasons.seasons_covered(date(2014, 6, 2), date(2026, 8, 20))
