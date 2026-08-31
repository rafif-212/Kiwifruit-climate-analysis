"""Join regional kiwifruit production to climate features.

The analysis panel: one row per **production unit x season x variety**, carrying
the yield outcome and the climate features for that unit's growing season.

## What joins to what

A production unit is either a Bay of Plenty district or a whole region, and it
must have a climate point. The mapping is one-to-one by construction, the
climate points were chosen to match Zespri's districts, not the other way round.

Deliberately excluded, each for a stated reason rather than by silent failure:

- **Bay of Plenty (parent row)**; its six districts are in the panel, so keeping
  the parent as well would count the same fruit twice.
- **Lower North Island, South Island**: Zespri aggregates spanning several
  regional councils. Attaching one climate series to them would attribute weather
  from one place to production from another.
- **Auckland**, a genuine kiwifruit region with no climate point in this project.
  A real gap, not a modelling choice.

## What the panel does not license

Rows are not independent. Every unit in a given season shares that season's
weather, so 300 rows are not 300 observations of a climate effect: the effective
sample for anything driven by season-level weather is closer to the **six
seasons**. Standard errors have to be clustered on season. This is issue E14 and
it is the single most important constraint on what the analysis may conclude.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.regions import (
    ZESPRI_AGGREGATE_REGIONS,
    UnmappedRegion,
    to_canonical,
    to_district,
)

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

PRODUCTION = INTERIM / "regional_production_long.parquet"
FEATURES = PROCESSED / "climate_features.parquet"

# Region-level production units and the climate point standing for each. Only
# regions with a point appear; the rest are reported as unmatched.
REGION_POINT: dict[str, str] = {
    "Northland": "Kerikeri",
    "Waikato": "Hamilton",
    "Gisborne": "Gisborne",
    "Hawke's Bay": "Hastings",
}

# The parent row whose children are already in the panel.
PARENT_REGION = "Bay of Plenty"


def _resolve_unit(region_raw: str, is_district: bool) -> tuple[str | None, str | None, str]:
    """Map a Zespri region label to (unit, climate point, reason-if-dropped)."""
    if is_district:
        district = to_district(region_raw)
        if district is None:
            return None, None, f"district label {region_raw!r} not recognised"
        return district, district, ""

    label = str(region_raw).strip()
    if label in ZESPRI_AGGREGATE_REGIONS:
        return None, None, "Zespri multi-council aggregate; no single climate series applies"

    try:
        canonical = to_canonical(label)
    except UnmappedRegion:
        return None, None, f"region {label!r} not in the canonical list"

    if canonical == PARENT_REGION:
        return None, None, "Bay of Plenty parent row; its districts are already in the panel"
    if canonical not in REGION_POINT:
        return None, None, f"{canonical} has no climate point in this project"
    return canonical, REGION_POINT[canonical], ""


def build_panel(
    production: pd.DataFrame | None = None, features: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (panel, join report). Nothing is dropped without a recorded reason."""
    production = production if production is not None else pd.read_parquet(PRODUCTION)
    features = features if features is not None else pd.read_parquet(FEATURES)

    wide = production.pivot_table(
        index=["variety", "region_raw", "is_district", "season_end_year"],
        columns="metric",
        values="value",
    ).reset_index()

    resolved = wide.region_raw.combine(
        wide.is_district, lambda r, d: _resolve_unit(r, d)
    )
    wide["unit"] = [r[0] for r in resolved]
    wide["place"] = [r[1] for r in resolved]
    wide["drop_reason"] = [r[2] for r in resolved]

    unmatched_units = wide[wide.unit.isna()]
    candidates = wide[wide.unit.notna()].copy()

    panel = candidates.merge(features, on=["place", "season_end_year"], how="left")
    no_climate = panel[panel.filter(like="whole_season__gdd").isna().all(axis=1)]
    panel = panel[~panel.index.isin(no_climate.index)]

    # A row with no production is not a zero-yield observation; it is a variety
    # not grown in that unit that season, and must not enter the analysis.
    panel["has_outcome"] = panel.te_per_ha.notna() & panel.producing_ha.notna()

    report = pd.concat(
        [
            unmatched_units.groupby("drop_reason").size().rename("rows").reset_index(),
            pd.DataFrame(
                [{"drop_reason": "no climate features for that place/season",
                  "rows": len(no_climate)}]
            ),
            pd.DataFrame(
                [{"drop_reason": "joined, but variety not grown there that season",
                  "rows": int((~panel.has_outcome).sum())}]
            ),
            pd.DataFrame(
                [{"drop_reason": "JOINED WITH OUTCOME", "rows": int(panel.has_outcome.sum())}]
            ),
        ],
        ignore_index=True,
    )
    return panel, report


if __name__ == "__main__":
    panel, report = build_panel()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(PROCESSED / "analysis_panel.parquet")

    total = int(report.rows.sum())
    print("=== JOIN REPORT ===")
    print(report.to_string(index=False))
    print(f"\n{total:,} production rows accounted for, none dropped silently")

    usable = panel[panel.has_outcome]
    print(f"\n=== PANEL ===")
    print(f"  rows with an outcome: {len(usable):,}")
    print(f"  production units:     {usable.unit.nunique()} "
          f"({', '.join(sorted(usable.unit.unique()))})")
    print(f"  seasons:              {usable.season_end_year.nunique()} "
          f"({usable.season_end_year.min()}-{usable.season_end_year.max()})")
    print(f"  varieties:            {usable.variety.nunique()}")
    print(f"\n  EFFECTIVE sample for season-level weather: "
          f"{usable.season_end_year.nunique()} seasons, not {len(usable):,} rows (E14)")

    print("\n=== yield (TE/ha), All varieties, by unit and season ===")
    av = usable[usable.variety == "All varieties"]
    print(av.pivot_table(index="unit", columns="season_end_year", values="te_per_ha")
          .to_string(float_format=lambda v: f"{v:,.0f}"))
    print(f"\nwritten -> {PROCESSED / 'analysis_panel.parquet'}")
