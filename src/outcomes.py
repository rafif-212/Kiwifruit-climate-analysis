"""Build the canonical kiwifruit outcome table, season grain.

Two sources publish the same figures. Zespri's annual reports are the primary
record; Fresh Facts republishes them and cites Zespri as its source. So the rule
is straightforward: **Zespri wins where it covers the season, Fresh Facts fills
the earlier seasons Zespri's tables do not reach, and every overlapping value is
compared rather than assumed.**

That comparison is not ceremonial. Across the overlap of 50 values, 49 agree:
10 of those only once publication rounding is allowed for, since Fresh Facts
gives volumes in millions to one decimal where Zespri gives exact thousands. The
single genuine conflict is season 2021 producing hectares, where Fresh Facts
published Zespri's *yield* figure instead. See docs/DECISIONS.md, 2026-08-27.

The outcome variable this exists to produce is `yield_trays_per_ha`, on the
trays-submitted basis, unbroken from season 2016 to 2025.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

ZESPRI = INTERIM / "zespri_industry_long.parquet"
FRESHFACTS = INTERIM / "freshfacts_canonical_long.parquet"

# Fresh Facts field names that mean the same thing as Zespri's.
FF_ALIASES = {"producing_ha_final": "producing_ha"}

# Fields carried into the outcome table, in output order.
FIELDS = (
    "trays_submitted_k",
    "trays_sold_k",
    "producing_ha",
    "yield_trays_per_ha",
    "ogr_per_ha",
    "growers",
)

# Published figures are rounded to whole units, so exact equality is the test:
# except where the two sources publish at different precision. Fresh Facts gives
# volumes in millions to one decimal (117.1), Zespri in exact thousands
# (117,094). Converting the former yields 117,100, which differs by 6 thousand
# trays without either source being wrong. Treating that as a conflict would
# bury the one conflict that is real.
TOLERANCE = 0.51
MILLIONS_TOLERANCE = 50.0  # half of the 0.1-million publication step, in thousands
CONVERTED_FROM_MILLIONS = frozenset({"trays_submitted_k", "trays_sold_k"})


def tolerance_for(field: str) -> float:
    """How close two published figures must be to count as agreeing.

    The looser tolerance applies only to the volume fields, which Fresh Facts
    publishes in millions to one decimal place.
    """
    return MILLIONS_TOLERANCE if field in CONVERTED_FROM_MILLIONS else TOLERANCE


def _load() -> tuple[pd.DataFrame, pd.DataFrame]:
    # Three Zespri reports overlap heavily, each republishes seven or eight
    # prior seasons. Take the most recent report for each season, which is the
    # publisher's own latest statement of it.
    zespri = (
        pd.read_parquet(ZESPRI)
        .sort_values("report")
        .drop_duplicates(["season_end_year", "field"], keep="last")
        [["season_end_year", "field", "value", "unit"]]
    )
    fresh = pd.read_parquet(FRESHFACTS)[["season_end_year", "field", "value", "unit"]]
    fresh = fresh.assign(field=fresh.field.replace(FF_ALIASES))

    # Fresh Facts reports volumes in millions on the older layout; Zespri uses
    # thousands throughout. Convert so the two are comparable at all.
    millions = fresh.field.isin(["trays_submitted_m", "trays_sold_m"])
    fresh.loc[millions, "value"] *= 1000
    fresh.loc[millions, "unit"] = "thousand trays"
    fresh.loc[millions, "field"] = fresh.loc[millions, "field"].str.replace("_m$", "_k", regex=True)
    return zespri, fresh


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (outcome table, cross-source comparison)."""
    zespri, fresh = _load()

    z = zespri.set_index(["season_end_year", "field"]).value
    f = fresh.set_index(["season_end_year", "field"]).value
    f = f[~f.index.duplicated(keep="first")]

    comparison = (
        pd.DataFrame({"zespri": z, "freshfacts": f})
        .dropna()
        .reset_index()
    )
    comparison["tolerance"] = comparison.field.map(
        lambda f: MILLIONS_TOLERANCE if f in CONVERTED_FROM_MILLIONS else TOLERANCE
    )
    comparison["delta"] = (comparison.zespri - comparison.freshfacts).abs()
    comparison["agrees"] = comparison.delta < comparison.tolerance
    comparison["rounding_only"] = comparison.agrees & comparison.delta.gt(TOLERANCE)

    rows = []
    seasons = sorted(set(z.index.get_level_values(0)) | set(f.index.get_level_values(0)))
    for season in seasons:
        for field in FIELDS:
            zv = z.get((season, field))
            fv = f.get((season, field))
            if zv is None and fv is None:
                continue
            if zv is not None:
                value, source = zv, "zespri_annual_report"
            else:
                value, source = fv, "freshfacts"
            tol = tolerance_for(field)
            both = zv is not None and fv is not None
            confirmed = both and abs(zv - fv) < tol
            conflict = both and abs(zv - fv) >= tol
            rows.append(
                {
                    "season_end_year": season,
                    "field": field,
                    "value": value,
                    "source": source,
                    "cross_confirmed": confirmed,
                    "sources_conflict": conflict,
                    "freshfacts_value": fv,
                }
            )

    long = pd.DataFrame(rows)
    return long, comparison


def to_wide(long: pd.DataFrame) -> pd.DataFrame:
    wide = long.pivot_table(index="season_end_year", columns="field", values="value", aggfunc="first")
    return wide[[c for c in FIELDS if c in wide.columns]]


if __name__ == "__main__":
    long, comparison = build()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    long.to_parquet(PROCESSED / "kiwifruit_outcomes_long.parquet")
    wide = to_wide(long)
    wide.to_parquet(PROCESSED / "kiwifruit_outcomes.parquet")

    overlap = len(comparison)
    disagree = comparison[~comparison.agrees]
    rounding = int(comparison.rounding_only.sum())
    print(f"cross-source overlap: {overlap} values, "
          f"{overlap - len(disagree)} agree ({rounding} of them within publication "
          f"rounding only), {len(disagree)} conflict")
    if not disagree.empty:
        print("\nCONFLICTS (Zespri taken as primary):")
        print(disagree.to_string(index=False))

    print("\n=== CANONICAL KIWIFRUIT OUTCOMES ===")
    print(wide.to_string(float_format=lambda v: f"{v:,.0f}"))

    y = long[(long.field == "yield_trays_per_ha")]
    print(f"\nyield_trays_per_ha: {len(y)} seasons "
          f"({y.season_end_year.min()}-{y.season_end_year.max()}), "
          f"{int(y.cross_confirmed.sum())} cross-confirmed by both sources")
    print(f"\nwritten -> {PROCESSED / 'kiwifruit_outcomes.parquet'}")
