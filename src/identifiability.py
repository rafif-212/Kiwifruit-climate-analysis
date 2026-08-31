"""What can this panel actually identify? A variance decomposition, run first.

The panel has 320 rows. That number is misleading and this module exists to say
by how much, before any model is fitted.

Every climate feature is decomposed into three parts:

- **between-season**, variation shared by all districts in a year. A wet year is
  wet everywhere.
- **between-unit**, variation that is a permanent characteristic of a district.
  One district is simply colder than another, every year.
- **residual**, district-by-season idiosyncrasy, the part that is neither.

The decomposition decides what each feature can support:

- A feature that is mostly **between-season** can only be tested against six
  season-level outcomes, whatever the row count says. Effective n is 6.
- A feature that is mostly **between-unit** can only be tested by comparing
  districts, which confounds it with everything else that differs between
  districts: soil, cultivar mix, orchard age, management. A district fixed
  effect absorbs the feature along with the confounders.
- Only the **residual** supports a comparison that is neither confounded by
  district nor collapsed to six points.

None of this is a defect in the data. It is a property of weather: synoptic
systems are larger than the Bay of Plenty, so districts share their weather.
Reporting it up front is the difference between an honest panel analysis and one
that quotes n = 320 and a narrow confidence interval it has not earned.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "data" / "processed" / "analysis_panel.parquet"

# Share of variance above which a feature is treated as dominated by one source.
DOMINANCE = 0.60

UNIT_COL, SEASON_COL = "unit", "season_end_year"


def decompose(panel: pd.DataFrame, column: str) -> dict[str, float] | None:
    """Between-season, between-unit and residual shares of a column's variance.

    Shares are computed against total sum of squares about the grand mean. They
    do not sum to exactly one when the panel is unbalanced, because the season
    and unit means are then not orthogonal; the residual absorbs the difference
    and is floored at zero.
    """
    frame = panel[[UNIT_COL, SEASON_COL, column]].dropna()
    if len(frame) < 6 or frame[column].nunique() < 3:
        return None

    grand = frame[column].mean()
    total = ((frame[column] - grand) ** 2).sum()
    if total <= 0:
        return None

    season_mean = frame.groupby(SEASON_COL)[column].transform("mean")
    unit_mean = frame.groupby(UNIT_COL)[column].transform("mean")

    between_season = ((season_mean - grand) ** 2).sum() / total
    between_unit = ((unit_mean - grand) ** 2).sum() / total
    return {
        "feature": column,
        "between_season": between_season,
        "between_unit": between_unit,
        "residual": max(0.0, 1.0 - between_season - between_unit),
        "n": len(frame),
    }


def within_season_cv(panel: pd.DataFrame, column: str) -> float:
    """Mean coefficient of variation across units, within a season.

    A near-zero value means every district saw effectively the same number, so
    the feature carries no cross-sectional information at all.
    """
    def cv(series: pd.Series) -> float:
        mean = series.mean()
        return series.std() / abs(mean) if mean else np.nan

    return panel.groupby(SEASON_COL)[column].apply(cv).mean()


def verdict(row: pd.Series) -> str:
    """What a feature with this variance structure can and cannot support."""
    if row.between_season >= DOMINANCE:
        return "season-level only; effective n = number of seasons"
    if row.between_unit >= DOMINANCE:
        return "district-level only; confounded with fixed district differences"
    if row.residual >= 0.25:
        return "has district-by-season variation; panel structure helps"
    return "mixed; no single source dominates"


def assess(panel: pd.DataFrame | None = None, features: list[str] | None = None) -> pd.DataFrame:
    panel = panel if panel is not None else pd.read_parquet(PANEL)
    panel = panel[panel.has_outcome & (panel.variety == "All varieties")]

    if features is None:
        features = [
            c for c in panel.columns
            if c.startswith(("whole_season__", "winter_chill__", "budbreak_flowering__",
                             "fruit_fill__", "harvest__"))
        ] + ["te_per_ha"]

    rows = [d for c in features if (d := decompose(panel, c)) is not None]
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["within_season_cv"] = [within_season_cv(panel, c) for c in out.feature]
    out["verdict"] = out.apply(verdict, axis=1)
    out["effective_n"] = np.where(
        out.between_season >= DOMINANCE,
        panel[SEASON_COL].nunique(),
        np.nan,
    )
    return out.sort_values("between_season", ascending=False).reset_index(drop=True)


if __name__ == "__main__":
    table = assess()
    out_path = ROOT / "data" / "processed" / "identifiability.parquet"
    table.to_parquet(out_path)

    show = table[table.feature.str.contains("gdd|chill|rain_mm|sunshine|dry_spell|te_per_ha")]
    print("=== WHAT THIS PANEL CAN IDENTIFY ===\n")
    print(f"{'feature':<40}{'season':>8}{'unit':>7}{'resid':>7}{'CV':>7}  verdict")
    for r in show.itertuples():
        print(f"  {r.feature:<38}{r.between_season:>7.0%}{r.between_unit:>7.0%}"
              f"{r.residual:>7.0%}{r.within_season_cv:>7.1%}  {r.verdict}")

    seasonal = table[table.between_season >= DOMINANCE]
    district = table[table.between_unit >= DOMINANCE]
    print(f"\n{len(seasonal)} features are season-dominated: effective n = "
          f"{int(seasonal.effective_n.iloc[0]) if len(seasonal) else 0}, "
          f"not the panel row count")
    print(f"{len(district)} features are district-dominated: not separable from "
          f"fixed district differences")
    print(f"\nwritten -> {out_path}")
