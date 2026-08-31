"""Climate-to-yield associations, at the strength the data actually supports.

`src/identifiability.py` establishes what may be asked. Its findings govern
everything here:

- 16 features are **season-dominated**, so they can only be tested against the
  five or six season-level outcomes. Effective n is the season count.
- 9 features are **district-dominated**, including every winter chill measure
  (69 to 83 percent between-unit). These cannot be separated from fixed district
  differences and are **not** reported as associations with climate.
- A few, longest dry spell above all, carry genuine district-by-season
  variation, and only there does the panel structure add anything.

## Inference

With five or six seasons, asymptotic p-values are meaningless. Every test here is
an **exact permutation test**: with n seasons there are n! orderings, and 720 or
fewer is small enough to enumerate completely rather than sample. The p-value is
the exact proportion of orderings producing a correlation at least as extreme.
No normality assumption, no large-sample approximation, no bootstrap noise.

The floor this puts on significance is worth stating plainly: with six seasons
the smallest attainable two-sided p-value is 2/720, about 0.003, and with five it
is 2/120, about 0.017. A single test can reach significance; a family of thirty
cannot survive correction. That is why the hypotheses below are **pre-committed**
and everything else is labelled exploratory.

## Pre-committed hypotheses

Fixed before any association was computed, each with a mechanism and a direction:

1. **Winter chill up, yield up.** Kiwifruit budbreak depends on accumulated
   chill. *Not testable*, see above. Recorded so its absence is visible.
2. **Fruit-fill growing degree days up, yield up.** Fruit sizing is temperature
   driven.
3. **Harvest rainfall up, yield down.** Wet harvests disrupt picking and raise
   rot loss.
4. **Fruit-fill dry spell longer, yield down.** Water stress during sizing.

Everything else computed here is exploratory and carries a Benjamini-Hochberg
correction, reported alongside the uncorrected value.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import factorial
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
PANEL = PROCESSED / "analysis_panel.parquet"
IDENTIFIABILITY = PROCESSED / "identifiability.parquet"

OUTCOME = "te_per_ha"

# Above this share of between-unit variance a feature is not reported as a
# climate association: it is a district characteristic wearing a climate name.
DISTRICT_DOMINANCE = 0.60

# Enumerate exactly below this many orderings; 8! is 40,320 and still cheap.
MAX_EXACT = 50_000


@dataclass(frozen=True)
class Hypothesis:
    feature: str
    direction: str  # "positive" or "negative"
    mechanism: str


PRE_COMMITTED: tuple[Hypothesis, ...] = (
    Hypothesis("winter_chill__chill_hours", "positive",
               "budbreak depends on accumulated winter chill"),
    Hypothesis("fruit_fill__gdd", "positive",
               "fruit sizing is temperature driven"),
    Hypothesis("harvest__rain_mm", "negative",
               "wet harvests disrupt picking and raise rot loss"),
    Hypothesis("fruit_fill__longest_dry_spell_days", "negative",
               "water stress during fruit sizing"),
)


def exact_permutation_p(x: np.ndarray, y: np.ndarray) -> tuple[float, float, int]:
    """Pearson r and its exact two-sided permutation p-value.

    Returns (r, p, n_orderings). Every permutation of y against a fixed x is
    enumerated, so the p-value is exact rather than sampled.
    """
    n = len(x)
    r = float(np.corrcoef(x, y)[0, 1])
    total = factorial(n)
    if total > MAX_EXACT:
        raise ValueError(f"{n} points gives {total:,} orderings; too many to enumerate")

    observed = abs(r)
    at_least_as_extreme = 0
    for order in permutations(range(n)):
        candidate = abs(np.corrcoef(x, y[list(order)])[0, 1])
        if candidate >= observed - 1e-12:
            at_least_as_extreme += 1
    return r, at_least_as_extreme / total, total


def benjamini_hochberg(p_values: np.ndarray) -> np.ndarray:
    """Adjusted p-values controlling the false discovery rate."""
    n = len(p_values)
    order = np.argsort(p_values)
    ranked = p_values[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def leave_one_out(x: np.ndarray, y: np.ndarray, labels: list) -> dict:
    """How much does the correlation depend on any single season?

    With six points a correlation can be produced almost entirely by one
    observation, and the coefficient does not say so. This drops each season in
    turn and reports the weakest correlation that remains, together with the
    season whose removal costs the most.

    Reported for every association, not only the ones that look fragile: a
    robustness check applied selectively is not a robustness check.
    """
    weakest_r, most_influential = None, None
    for i, label in enumerate(labels):
        keep = np.ones(len(x), dtype=bool)
        keep[i] = False
        # Dropping a season can leave a feature constant, which makes the
        # correlation undefined rather than zero. Treat it as no information.
        if np.std(x[keep]) == 0 or np.std(y[keep]) == 0:
            r = 0.0
        else:
            r = float(np.corrcoef(x[keep], y[keep])[0, 1])
        if weakest_r is None or abs(r) < abs(weakest_r):
            weakest_r, most_influential = r, label
    return {"r_without_most_influential": weakest_r,
            "most_influential_season": most_influential}


def season_level(panel: pd.DataFrame, feature: str) -> dict | None:
    """Collapse to one point per season, then test. Effective n = seasons."""
    frame = panel[["season_end_year", feature, OUTCOME]].dropna()
    if frame.empty:
        return None
    seasonal = frame.groupby("season_end_year").mean()
    if len(seasonal) < 4:
        return None

    x = seasonal[feature].to_numpy(float)
    y = seasonal[OUTCOME].to_numpy(float)
    r, p, orderings = exact_permutation_p(x, y)
    rho = float(stats.spearmanr(x, y).statistic)
    influence = leave_one_out(x, y, list(seasonal.index))
    return {
        "feature": feature,
        "n_seasons": len(seasonal),
        "pearson_r": r,
        "spearman_rho": rho,
        "p_exact": p,
        "orderings": orderings,
        "min_attainable_p": 2 / orderings,
        **influence,
        # A correlation that halves when one season is removed is describing that
        # season, not a relationship across the range.
        "fragile": abs(influence["r_without_most_influential"]) < abs(r) * 0.7,
    }


# The two mature varieties that dominate production. Each covers six seasons
# where the all-variety aggregate covers only five, and running them separately
# turns the variety split into a genuine contrast: given the same weather, do
# Hayward and G3 respond alike? Organic pools and RubyRed are excluded: organic
# management confounds the climate signal, and RubyRed's yield is driven by vine
# age (see IMMATURE_VARIETIES in src/varieties.py).
ANALYSIS_VARIETIES: tuple[str, ...] = ("SunGold", "Green")


def load(variety: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    panel = pd.read_parquet(PANEL)
    panel = panel[panel.has_outcome & (panel.variety == variety)]
    ident = pd.read_parquet(IDENTIFIABILITY)
    return panel, ident


def run(variety: str = "SunGold") -> tuple[pd.DataFrame, pd.DataFrame]:
    panel, ident = load(variety)
    district_dominated = set(
        ident.loc[ident.between_unit >= DISTRICT_DOMINANCE, "feature"]
    )

    pre_rows = []
    for hypothesis in PRE_COMMITTED:
        if hypothesis.feature in district_dominated:
            pre_rows.append(
                {
                    "feature": hypothesis.feature,
                    "expected": hypothesis.direction,
                    "mechanism": hypothesis.mechanism,
                    "status": "NOT TESTABLE - district-dominated variance",
                }
            )
            continue
        result = season_level(panel, hypothesis.feature)
        if result is None:
            pre_rows.append({"feature": hypothesis.feature, "expected": hypothesis.direction,
                             "mechanism": hypothesis.mechanism, "status": "no data"})
            continue
        sign = "positive" if result["pearson_r"] > 0 else "negative"
        result.update(
            expected=hypothesis.direction,
            mechanism=hypothesis.mechanism,
            direction_matches=sign == hypothesis.direction,
            status="tested",
        )
        pre_rows.append(result)

    candidates = [
        c for c in panel.columns
        if c.startswith(("whole_season__", "winter_chill__", "budbreak_flowering__",
                         "fruit_fill__", "harvest__"))
        and c not in district_dominated
        and c not in {h.feature for h in PRE_COMMITTED}
    ]
    exp_rows = [r for c in candidates if (r := season_level(panel, c)) is not None]
    exploratory = pd.DataFrame(exp_rows)
    if not exploratory.empty:
        exploratory["p_adjusted"] = benjamini_hochberg(exploratory.p_exact.to_numpy())
        exploratory = exploratory.sort_values("p_exact").reset_index(drop=True)

    return pd.DataFrame(pre_rows), exploratory


def _report(variety: str, pre: pd.DataFrame, exploratory: pd.DataFrame) -> None:
    print(f"\n{'=' * 72}\n{variety.upper()}\n{'=' * 72}")
    print("\n=== PRE-COMMITTED HYPOTHESES ===\n")
    for row in pre.itertuples():
        print(f"  {row.feature}")
        print(f"    mechanism : {row.mechanism}")
        print(f"    expected  : {row.expected}")
        if row.status != "tested":
            print(f"    RESULT    : {row.status}\n")
            continue
        print(f"    r = {row.pearson_r:+.3f}   rho = {row.spearman_rho:+.3f}   "
              f"exact p = {row.p_exact:.3f}   (n = {row.n_seasons} seasons)")
        print(f"    direction matches prediction: "
              f"{'yes' if row.direction_matches else 'NO'}")
        print(f"    drop {row.most_influential_season}: r = "
              f"{row.r_without_most_influential:+.3f}"
              f"{'   <-- FRAGILE, leans on one season' if row.fragile else ''}")
        print(f"    smallest p this n could ever give: {row.min_attainable_p:.3f}\n")

    if not exploratory.empty:
        print("=== EXPLORATORY (Benjamini-Hochberg corrected) ===\n")
        cols = ["feature", "pearson_r", "p_exact", "p_adjusted",
                "r_without_most_influential", "most_influential_season", "fragile"]
        print(exploratory[cols].head(8).to_string(index=False,
              float_format=lambda v: f"{v:.3f}"))
        survivors = exploratory[exploratory.p_adjusted < 0.05]
        print(f"\n  {len(survivors)} of {len(exploratory)} survive correction at 0.05")


if __name__ == "__main__":
    results = {}
    for variety in ANALYSIS_VARIETIES:
        pre, exploratory = run(variety)
        results[variety] = (pre, exploratory)
        slug = variety.lower()
        pre.to_parquet(PROCESSED / f"associations_precommitted_{slug}.parquet")
        if not exploratory.empty:
            exploratory.to_parquet(PROCESSED / f"associations_exploratory_{slug}.parquet")
        _report(variety, pre, exploratory)

    print(f"\n{'=' * 72}")
    print("VARIETY CONTRAST: same districts, same seasons, same weather")
    print(f"{'=' * 72}")
    first, second = ANALYSIS_VARIETIES
    left, right = results[first][1], results[second][1]
    if not left.empty and not right.empty:
        merged = left[["feature", "pearson_r"]].merge(
            right[["feature", "pearson_r"]], on="feature",
            suffixes=(f"_{first}", f"_{second}"),
        )
        merged["gap"] = (
            merged[f"pearson_r_{first}"] - merged[f"pearson_r_{second}"]
        ).abs()
        merged["same_sign"] = (
            np.sign(merged[f"pearson_r_{first}"]) == np.sign(merged[f"pearson_r_{second}"])
        )
        print(f"\n  features compared : {len(merged)}")
        print(f"  agree on sign     : {int(merged.same_sign.sum())} "
              f"({merged.same_sign.mean():.0%})")
        print(f"  mean |r| gap      : {merged.gap.mean():.3f}")
        print("\n  largest divergences between the two varieties:")
        print(merged.sort_values("gap", ascending=False).head(5)
              .to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
