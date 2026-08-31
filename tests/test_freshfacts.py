"""Tests for the Fresh Facts extractor and reconciler.

These lock in the two behaviours that would fail silently if broken: season
labels resolving to the wrong year, and a row label leaking a number into the
data. Both happened during development and neither raised an error at the time.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.freshfacts import _cells, _find_header, season_end_year
from src.freshfacts_reconcile import detect_row_shift, reconcile_field


class TestSeasonEndYear:
    """A season is named by the calendar year it ends in ("ends 31 March")."""

    @pytest.mark.parametrize(
        "label,expected",
        [
            ("2015", 2015),
            ("2000", 2000),
            ("2014/15", 2015),
            ("2004/05", 2005),
            ("2009/10", 2010),      # century rollover
            ("1999/00", 2000),      # millennium rollover
            ("2024/25", 2025),
        ],
    )
    def test_parses(self, label: str, expected: int) -> None:
        assert season_end_year(label) == expected

    def test_old_and_new_label_styles_agree(self) -> None:
        # The 2015 edition writes "2015"; the 2018 edition writes "2014/15".
        # They are the same season and must not become two.
        assert season_end_year("2015") == season_end_year("2014/15")

    @pytest.mark.parametrize("label", ["Growers", "12,373", "", "$96,033", "3.6kg"])
    def test_rejects_non_seasons(self, label: str) -> None:
        assert season_end_year(label) is None


class TestFindHeader:
    def test_finds_prefixed_header(self) -> None:
        lines = ["Sector profiles", "Season (ends 31 March) 2000 2005 2010 2014 2015"]
        assert _find_header(lines) == (1, [2000, 2005, 2010, 2014, 2015])

    def test_finds_bare_header(self) -> None:
        """Editions from 2023 print the labels with no prefix."""
        lines = ["Sector Profile Kiwifruit", "2018/19 2019/20 2020/21 2021/22 2022/23"]
        assert _find_header(lines) == (1, [2019, 2020, 2021, 2022, 2023])

    def test_tolerates_trailing_narrative(self) -> None:
        """The 2020 edition bleeds body text onto the end of the header row."""
        lines = ["Season (ends 31 March) 2004/05 2009/10 2014/15 2018/19 2019/20 pollination"]
        assert _find_header(lines) == (0, [2005, 2010, 2015, 2019, 2020])

    def test_does_not_mistake_a_data_row_for_a_header(self) -> None:
        lines = ["Hectares 12,373 11,650 12,072 13,610 14,512"]
        assert _find_header(lines) is None


class TestCells:
    def test_takes_leading_cells_only(self) -> None:
        """Narrative text follows the data on several rows."""
        line = " 10,934 12,525 11,233 12,578 12,692 almost 5,000 producing hectares"
        assert _cells(line) == [10934, 12525, 11233, 12578, 12692]

    def test_strips_currency(self) -> None:
        line = " $34,738 $39,142 $57,369 $96,033 $107,142"
        assert _cells(line) == [34738, 39142, 57369, 96033, 107142]

    def test_returns_none_when_short(self) -> None:
        assert _cells(" 54.2 85.8") is None

    def test_label_number_must_not_become_a_cell(self) -> None:
        """Regression: '(3.6kg trays sold)' shifted every season by one column.

        The label is stripped by the caller, so what reaches _cells starts at the
        first real value. If the label ever leaks through again, the first cell
        becomes 3.6 and this asserts the difference.
        """
        stripped = " 158,077 175,033 158,726 135,643 193,006"
        assert _cells(stripped)[0] == 158077

        leaked = "(3.6kg trays sold) 158,077 175,033 158,726 135,643 193,006"
        assert _cells(leaked)[0] == 3.6  # what the bug produced


class TestDetectRowShift:
    def test_detects_hectares_carrying_yield(self) -> None:
        long = pd.DataFrame(
            [
                {"edition": "2020", "season_end_year": 2020,
                 "field": "yield_trays_per_ha", "value": 11650.0},
                {"edition": "2020", "season_end_year": 2020,
                 "field": "producing_ha", "value": 12905.0},
                {"edition": "2023", "season_end_year": 2020,
                 "field": "hectares_as_published", "value": 11650.0},
            ]
        )
        hits = detect_row_shift(long)
        assert len(hits) == 1
        assert hits.iloc[0].edition == "2023"
        assert hits.iloc[0].season_end_year == 2020

    def test_leaves_a_genuine_hectare_value_alone(self) -> None:
        long = pd.DataFrame(
            [
                {"edition": "2020", "season_end_year": 2020,
                 "field": "yield_trays_per_ha", "value": 11650.0},
                {"edition": "2025", "season_end_year": 2020,
                 "field": "hectares_as_published", "value": 12905.0},
            ]
        )
        assert detect_row_shift(long).empty


class TestReconcileField:
    def _long(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {"edition": "2015", "season_end_year": 2015, "field": "yield_trays_per_ha",
                 "value": 8706.0, "unit": "trays/ha"},
                {"edition": "2016", "season_end_year": 2015, "field": "yield_trays_per_ha",
                 "value": 8662.0, "unit": "trays/ha"},
                {"edition": "2017", "season_end_year": 2015, "field": "yield_trays_per_ha",
                 "value": 8662.0, "unit": "trays/ha"},
            ]
        )

    def test_takes_the_later_edition_and_records_the_revision(self) -> None:
        out = reconcile_field(self._long(), "yield_trays_per_ha", rejected=set())
        row = out.iloc[0]
        assert row.value == 8662.0
        assert not row.agreed  # numpy bool: compare by truth, not identity
        assert row.revised_from == 8706.0
        assert row.source_edition == "2017"

    def test_rejected_values_are_excluded(self) -> None:
        out = reconcile_field(
            self._long(), "yield_trays_per_ha", rejected={("2016", 2015), ("2017", 2015)}
        )
        assert out.iloc[0].value == 8706.0
        assert out.iloc[0].n_editions == 1


class TestZespriExtractor:
    """Zespri's table is the primary source; Fresh Facts republishes it."""

    def test_season_labels_resolve_to_end_year(self) -> None:
        from src.zespri import season_end_year as z_season

        assert z_season("2020/21") == 2021
        assert z_season("2009/10") == 2010
        assert z_season("2024/25") == 2025
        assert z_season("Producing hectares") is None

    def test_footnote_marker_must_not_become_a_cell(self) -> None:
        """Regression: "Number of producers2" put the footnote 2 in the first cell.

        Every season then shifted by one and the oldest was dropped. Nothing
        errored; it surfaced only as an implausible grower count of 2.
        """
        from src.zespri import ROWS

        pattern, _ = ROWS["growers"]
        line = "Number of producers2 2,804 2,843 2,813 2,792"
        match = pattern.match(line)
        assert match is not None
        rest = line[match.end():]
        assert "2,804" in rest
        assert rest.strip().split()[0] == "2,804"  # not the footnote marker

    def test_trays_sold_does_not_match_the_percentage_row(self) -> None:
        from src.zespri import ROWS

        pattern, _ = ROWS["trays_sold_k"]
        assert pattern.match("Trays sold 193,006 135,643") is not None
        assert pattern.match("Trays sold as a percentage of trays supplied 98.1%") is None


class TestOutcomeTolerance:
    def test_volume_fields_allow_publication_rounding(self) -> None:
        from src.outcomes import tolerance_for

        # Fresh Facts publishes 117.1 million; Zespri 117,094 thousand.
        assert abs(117094 - 117100) < tolerance_for("trays_sold_k")

    def test_hectares_require_exact_agreement(self) -> None:
        from src.outcomes import tolerance_for

        # The season 2021 defect is 1,262 hectares and must not be tolerated.
        assert abs(13334 - 12072) > tolerance_for("producing_ha")
