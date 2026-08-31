"""Growing-season definition for New Zealand kiwifruit.

A southern-hemisphere growing season spans two calendar years, so a season needs
a label and that label needs a convention. The convention here is the industry's
own: **Zespri and Fresh Facts both label a season by the calendar year it ends
in, and their season ends 31 March.** Fresh Facts prints it on the table header,
"Season (ends 31 March)".

That settles the label. It does not settle the harder question.

## Which growing season produces the crop reported under season Y?

This matters more than anything else in this module. If the offset is wrong by a
year, every climate-to-outcome association computed downstream is meaningless
while still looking entirely reasonable.

Zespri's season Y runs 1 April (Y-1) to 31 March (Y). New Zealand kiwifruit is
harvested roughly March to June, so the crop sold across season Y is the crop
**picked in autumn of year Y-1**, which grew over the spring and summer before
that. Working back from harvest:

| Phase | Window for season Y |
|---|---|
| Winter chill (drives budbreak) | 1 Jun to 31 Aug of **Y-2** |
| Budbreak and flowering | 1 Sep to 30 Nov of **Y-2** |
| Fruit fill | 1 Dec of **Y-2** to 28/29 Feb of **Y-1** |
| Harvest | 1 Mar to 30 Jun of **Y-1** |

So the full window for season Y is **1 June (Y-2) to 30 June (Y-1)**, thirteen
months, starting a full winter before budbreak because kiwifruit budbreak depends
on accumulated winter chill.

## How that offset was established, and its status

It is **inferred**, not quoted from a definition. Three things support it:

1. Zespri's 2023/24 report describes "difficult growing conditions" and less New
   Zealand fruit. Season 2024 yield is 9,469 trays/ha, the lowest in the series.
   Under this offset that crop grew over the summer of 2022/23 and was picked in
   autumn 2023, the season affected by Cyclone Gabrielle in February 2023.
2. Zespri's 2024/25 report describes "improved growing conditions" and "largely
   favourable weather". Season 2025 yield recovers to 12,838 on a record 193
   million trays, which matches the widely reported record harvest of 2024.
3. The financial year arithmetic: a March-to-June harvest falls almost entirely
   inside the April-to-March year that ends the following March.

No Zespri document found so far states the harvest-to-season mapping outright.
Until one does, this is recorded as an open assumption in `docs/ISSUES.md`.
`shift_seasons` exists so the whole analysis can be re-run under a different
offset and the result compared, rather than the assumption being buried.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# The industry season boundary, printed on the Fresh Facts table header.
SEASON_END_MONTH = 3
SEASON_END_DAY = 31

# Years before harvest that the growing window opens. Winter chill accumulates
# the winter before budbreak, which is itself the spring before harvest.
GROWING_WINDOW_START_YEARS_BEFORE_HARVEST = 1
GROWING_WINDOW_START_MONTH = 6  # 1 June

# Harvest runs March to June of the year before the season label.
HARVEST_END_MONTH = 6
HARVEST_END_DAY = 30


@dataclass(frozen=True)
class Phase:
    """One named stretch of the growing season, as a half-open date range."""

    name: str
    start: date
    end: date

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


def harvest_year(season_end_year: int) -> int:
    """The calendar year the crop reported under this season was picked in."""
    return season_end_year - 1


def growing_season_window(season_end_year: int) -> tuple[date, date]:
    """Full climate window for a season: 1 June (Y-2) to 30 June (Y-1)."""
    pick = harvest_year(season_end_year)
    start = date(pick - GROWING_WINDOW_START_YEARS_BEFORE_HARVEST,
                 GROWING_WINDOW_START_MONTH, 1)
    end = date(pick, HARVEST_END_MONTH, HARVEST_END_DAY)
    return start, end


def phases(season_end_year: int) -> tuple[Phase, ...]:
    """The four phases, in order. Boundaries are inclusive on both ends.

    These are agronomic approximations, not observed phenology. Budbreak and
    harvest dates vary by region, cultivar and season, and the project has no
    orchard-level phenology to refine them with. Stated here so a reader can see
    the assumption rather than infer it from the code.
    """
    pick = harvest_year(season_end_year)
    prior = pick - 1
    return (
        Phase("winter_chill", date(prior, 6, 1), date(prior, 8, 31)),
        Phase("budbreak_flowering", date(prior, 9, 1), date(prior, 11, 30)),
        Phase("fruit_fill", date(prior, 12, 1), date(pick, 2, 28 + _leap(pick))),
        Phase("harvest", date(pick, 3, 1), date(pick, HARVEST_END_MONTH, HARVEST_END_DAY)),
    )


def _leap(year: int) -> int:
    return 1 if (year % 4 == 0 and year % 100 != 0) or year % 400 == 0 else 0


def date_to_seasons(day: date) -> tuple[int, ...]:
    """Every season whose growing window contains this date. Usually one; in June, two.

    **The windows overlap by one month, and that is correct.** A window runs
    thirteen months (1 June Y-2 to 30 June Y-1) while consecutive seasons are
    twelve months apart, so each June belongs to two windows: it is the tail of
    one season's harvest and the opening of the next season's winter chill. Both
    are true agronomically, picking can run into June while chill accumulation
    for the following crop has already begun.

    This returns a tuple rather than a single value because collapsing that
    ambiguity to one answer would silently attribute June weather to one season
    and not the other. Callers building per-season features should aggregate over
    each season's own window and let June contribute to both.
    """
    found = []
    for candidate in (day.year + 1, day.year + 2):
        start, end = growing_season_window(candidate)
        if start <= day <= end:
            found.append(candidate)
    return tuple(found)


def date_to_phases(day: date) -> tuple[tuple[int, str], ...]:
    """(season, phase) for every window containing this date. Two entries in June."""
    out = []
    for season in date_to_seasons(day):
        for phase in phases(season):
            if phase.contains(day):
                out.append((season, phase.name))
                break
    return tuple(out)


def shift_seasons(season_end_year: int, offset: int) -> int:
    """Re-label a season under a different harvest-offset assumption.

    The offset from harvest to reported season is inferred (see module docstring).
    This exists so the analysis can be re-run with offset -1 or +1 and the
    associations compared. If the finding survives all three, the assumption was
    not carrying it. If it does not, that is the finding.
    """
    return season_end_year + offset


def seasons_covered(first_day: date, last_day: date) -> list[int]:
    """Seasons whose full growing window lies inside an available date range.

    Partial coverage returns nothing for that season. A season with a truncated
    window would produce a growing-degree-day total that looks like a low year
    rather than a missing one.
    """
    covered = []
    for season in range(first_day.year, last_day.year + 3):
        start, end = growing_season_window(season)
        if start >= first_day and end <= last_day:
            covered.append(season)
    return covered
