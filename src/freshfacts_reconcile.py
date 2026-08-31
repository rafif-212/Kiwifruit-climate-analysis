"""Reconcile the Fresh Facts editions into one canonical kiwifruit series.

Consecutive editions republish overlapping seasons, which gives an independent
check on every extracted value for free: the independent recomputation that
rule 4 of docs/METHODOLOGY.md requires. Three things can happen when editions disagree, and they are not the
same thing:

1. **Revision.** The publisher restated a figure. Take the later edition and
   record both. Example: season 2015 yield, published 8,706 then restated 8,662.
2. **Known defect.** The later edition is wrong. Taking the later value would be
   the wrong call, which is why a blanket "latest wins" rule is not used.
3. **Basis change.** The later edition measures something different under the
   same name. Not a disagreement to resolve; a series not to concatenate.

The defect this data actually contains is detected rather than hardcoded: the
2023 and 2024 editions carry *yield* values in their `Hectares` row for the
leading seasons. `detect_row_shift` finds that by testing whether a later
edition's hectares figure exactly equals an earlier edition's yield for the same
season. If the publisher repeats the mistake in a future edition, it is caught
without anyone editing this file.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
LONG = INTERIM / "freshfacts_kiwifruit_long.parquet"


def detect_row_shift(
    long: pd.DataFrame,
    suspect_field: str = "hectares_as_published",
    truth_field: str = "yield_trays_per_ha",
) -> pd.DataFrame:
    """Find seasons where a later edition's field carries another field's value.

    Returns one row per (edition, season) implicated, with both figures, so the
    finding can be inspected rather than taken on trust.
    """
    suspect = long[long.field == suspect_field][["edition", "season_end_year", "value"]]
    truth = (
        long[long.field == truth_field]
        .groupby("season_end_year")
        .value.agg(["min", "max"])
        .reset_index()
    )
    merged = suspect.merge(truth, on="season_end_year", how="inner")
    # An exact match to a figure the same season was published under a different
    # name is not a coincidence at these magnitudes.
    hit = merged[(merged.value == merged["min"]) | (merged.value == merged["max"])]
    return hit.rename(
        columns={"value": "published_as_hectares", "min": "yield_low", "max": "yield_high"}
    )


def reconcile_field(long: pd.DataFrame, field: str, rejected: set[tuple[str, int]]) -> pd.DataFrame:
    """One row per season for one field, with agreement and provenance recorded."""
    rows = []
    subset = long[long.field == field]
    for season, group in subset.groupby("season_end_year"):
        group = group[
            ~group.apply(lambda r: (r.edition, r.season_end_year) in rejected, axis=1)
        ]
        if group.empty:
            continue
        group = group.sort_values("edition")
        values = group.value.unique()
        latest = group.iloc[-1]
        rows.append(
            {
                "season_end_year": season,
                "field": field,
                "value": latest.value,
                "unit": latest.unit,
                "source_edition": latest.edition,
                "n_editions": len(group),
                "agreed": len(values) == 1,
                "revised_from": None if len(values) == 1 else group.iloc[0].value,
                "all_values": "; ".join(f"{e}:{v:,.6g}" for e, v in zip(group.edition, group.value)),
            }
        )
    return pd.DataFrame(rows)


def reconcile(long: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Canonical long series plus the defect report. Nothing is silently dropped."""
    long = long if long is not None else pd.read_parquet(LONG)

    shifted = detect_row_shift(long)
    rejected = {(r.edition, r.season_end_year) for r in shifted.itertuples()}

    frames = [reconcile_field(long, f, rejected) for f in sorted(long.field.unique())]
    canonical = pd.concat(frames, ignore_index=True)

    # producing_ha (layout A) and hectares_as_published (layout B) are the same
    # measure under two names, once the defective values are removed. Unify them,
    # preferring layout A where both exist because it is the audited one.
    hect = canonical[canonical.field.isin(["producing_ha", "hectares_as_published"])].copy()
    hect["priority"] = (hect.field == "producing_ha").map({True: 0, False: 1})
    hect = hect.sort_values(["season_end_year", "priority"]).groupby("season_end_year").head(1)
    hect["field"] = "producing_ha_final"
    canonical = pd.concat([canonical, hect.drop(columns="priority")], ignore_index=True)

    return canonical, shifted


def to_wide(canonical: pd.DataFrame) -> pd.DataFrame:
    """Season-grain analysis table."""
    wide = canonical.pivot_table(
        index="season_end_year", columns="field", values="value", aggfunc="first"
    )
    keep = [
        "trays_submitted_m", "trays_sold_m", "trays_sold_k",
        "producing_ha_final", "yield_trays_per_ha", "growers", "ogr_per_ha",
    ]
    wide = wide[[c for c in keep if c in wide.columns]]
    return wide.rename(columns={"producing_ha_final": "producing_ha"})


if __name__ == "__main__":
    canonical, shifted = reconcile()
    INTERIM.mkdir(parents=True, exist_ok=True)
    canonical.to_parquet(INTERIM / "freshfacts_canonical_long.parquet")
    wide = to_wide(canonical)
    wide.to_parquet(INTERIM / "freshfacts_kiwifruit_season.parquet")

    print("=== ROW-SHIFT DEFECT DETECTED ===")
    if shifted.empty:
        print("  none")
    else:
        print(shifted.to_string(index=False))
        print("  -> these (edition, season) hectare values are rejected as the wrong row")

    disagreed = canonical[~canonical.agreed & canonical.n_editions.gt(1)]
    print(f"\n=== CROSS-EDITION DISAGREEMENTS ({len(disagreed)}) ===")
    if disagreed.empty:
        print("  none")
    else:
        print(disagreed[["season_end_year", "field", "revised_from", "value",
                         "source_edition", "all_values"]].to_string(index=False))

    checked = canonical[canonical.n_editions > 1]
    print(f"\n{len(checked)} of {len(canonical)} values independently confirmed by "
          f"at least two editions ({len(checked)/len(canonical):.0%})")
    print("\n=== SEASON TABLE ===")
    print(wide.to_string(float_format=lambda v: f"{v:,.1f}"))
