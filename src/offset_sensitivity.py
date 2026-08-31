"""Does the harvest-to-season offset assumption carry the findings?

`src/seasons.py` assumes the crop reported under season Y was picked in autumn of
**Y-1**, so climate features for season Y are computed over 1 June (Y-2) to
30 June (Y-1). That offset is **inferred**, not quoted from any Zespri
definition; it rests on two narrative anchors and financial-year arithmetic
(issue E10).

If it is wrong by a year, every association is meaningless while still looking
entirely reasonable. So it is tested rather than trusted: the whole analysis is
re-run pairing each production season with the climate window one year earlier
and one year later, and the associations compared.

**Reading the result.** An association that holds at all three offsets is not
being produced by the alignment. One that appears only at offset 0 is either the
correct alignment finding real signal, or the assumption manufacturing a result;
and six seasons cannot distinguish those two. One that is *stronger* at a
non-zero offset is a warning that the assumption is wrong.

Shifting costs a season of overlap at one end, so the shifted runs have five
seasons against six. Correlations are therefore not exactly comparable in
magnitude; the sign and the rough size are what the test is for.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis import OUTCOME, exact_permutation_p, leave_one_out

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"

# Offsets in years applied to the climate window. +1 pairs production season Y
# with the climate window this project labels Y+1, that is, the assumption that
# the crop is picked a year later than assumed.
OFFSETS: tuple[int, ...] = (-1, 0, +1)

# The features worth tracking: the one association that survived its robustness
# check, plus the pre-committed set, plus the strongest exploratory results.
TRACKED: tuple[str, ...] = (
    "fruit_fill__rain_mm",
    "budbreak_flowering__rain_mm",
    "whole_season__rain_mm",
    "harvest__rain_mm",
    "fruit_fill__longest_dry_spell_days",
    "fruit_fill__sunshine_hours",
    "fruit_fill__gdd",
)


def _paired(variety: str, offset: int) -> pd.DataFrame:
    """Season-level climate and outcome, paired under one offset assumption."""
    panel = pd.read_parquet(PROCESSED / "analysis_panel.parquet")
    panel = panel[panel.has_outcome & (panel.variety == variety)]

    outcome = (
        panel.groupby("season_end_year")[OUTCOME].mean().rename(OUTCOME).reset_index()
    )
    climate_cols = [c for c in TRACKED if c in panel.columns]
    climate = panel.groupby("season_end_year")[climate_cols].mean().reset_index()

    # Move the climate label so that production season Y meets the window this
    # project labelled Y + offset.
    climate["season_end_year"] = climate["season_end_year"] - offset
    return outcome.merge(climate, on="season_end_year", how="inner")


def run(varieties: tuple[str, ...] = ("SunGold", "Green")) -> pd.DataFrame:
    rows = []
    for variety in varieties:
        for offset in OFFSETS:
            paired = _paired(variety, offset)
            if len(paired) < 4:
                continue
            for feature in TRACKED:
                if feature not in paired.columns:
                    continue
                frame = paired[["season_end_year", feature, OUTCOME]].dropna()
                if len(frame) < 4 or frame[feature].nunique() < 3:
                    continue
                x = frame[feature].to_numpy(float)
                y = frame[OUTCOME].to_numpy(float)
                r, p, _ = exact_permutation_p(x, y)
                influence = leave_one_out(x, y, list(frame.season_end_year))
                rows.append(
                    {
                        "variety": variety,
                        "offset": offset,
                        "feature": feature,
                        "n_seasons": len(frame),
                        "pearson_r": r,
                        "p_exact": p,
                        "r_without_most_influential": influence[
                            "r_without_most_influential"
                        ],
                    }
                )
    return pd.DataFrame(rows)


def summarise(results: pd.DataFrame) -> pd.DataFrame:
    """Per feature and variety: does the sign and rough size hold across offsets?"""
    rows = []
    for (variety, feature), group in results.groupby(["variety", "feature"]):
        by_offset = group.set_index("offset").pearson_r
        if 0 not in by_offset.index:
            continue
        baseline = by_offset[0]
        others = by_offset.drop(0)
        rows.append(
            {
                "variety": variety,
                "feature": feature,
                "r_at_0": baseline,
                "r_at_minus1": by_offset.get(-1, np.nan),
                "r_at_plus1": by_offset.get(1, np.nan),
                "sign_holds": bool((np.sign(others) == np.sign(baseline)).all()),
                # A shifted offset producing a stronger association than the
                # assumed one is evidence the assumption is wrong.
                "stronger_elsewhere": bool((others.abs() > abs(baseline) + 0.05).any()),
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    results = run()
    results.to_parquet(PROCESSED / "offset_sensitivity.parquet")
    summary = summarise(results)

    print("=== SEASON OFFSET SENSITIVITY (issue E10) ===")
    print("offset 0 is the assumed alignment: crop picked in autumn of Y-1\n")
    for variety in ("SunGold", "Green"):
        subset = summary[summary.variety == variety]
        if subset.empty:
            continue
        print(f"{variety}")
        print(subset[["feature", "r_at_minus1", "r_at_0", "r_at_plus1",
                      "sign_holds", "stronger_elsewhere"]]
              .to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
        print()

    holds = summary[summary.sign_holds & ~summary.stronger_elsewhere]
    warned = summary[summary.stronger_elsewhere]
    print(f"features whose sign holds at all three offsets and are not stronger "
          f"elsewhere: {len(holds)} of {len(summary)}")
    if not warned.empty:
        print("\nWARNING, stronger at a shifted offset than at the assumed one:")
        print(warned[["variety", "feature", "r_at_minus1", "r_at_0", "r_at_plus1"]]
              .to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
    print(f"\nwritten -> {PROCESSED / 'offset_sensitivity.parquet'}")
