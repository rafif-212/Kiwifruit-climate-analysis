"""Per-district, per-season climate features.

Built from Open-Meteo daily reanalysis, which `docs/DECISIONS.md` (2026-08-26)
established as primary: its finer grid places every point within a plausible
elevation of the growing flats, where NASA POWER puts Cromwell 579 m too high.
NASA POWER is retained as the independent cross-check, not as an input here.

Features are computed over the four phases defined in `src/seasons.py`, because a
season total hides where in the season the weather fell. Ten degree-days short in
fruit fill is not the same event as ten short during harvest.

## Two choices that need stating rather than assuming

**Growing degree day base temperature.** `GDD_BASE_C = 10.0`. Kiwifruit is a
warm-temperate vine and 10 C is the base most commonly used for *Actinidia* in
New Zealand work. It is a convention, not a measurement, and the analysis is
re-runnable at other bases via `gdd_base`: if a finding only holds at one base
it is a property of the base, not of the crop.

**Winter chill.** Kiwifruit budbreak depends on accumulated winter chill, and Bay
of Plenty sits close to the margin; which is why hydrogen cyanamide is used
there at all. Chill is conventionally counted in **hours** at or below 7.2 C, and
we have daily minima and maxima, not hourly readings. Hourly temperature is
therefore estimated from the daily range by a two-piece sine, and that estimate
is validated against real hourly station observations in
`src/chill_validation.py`. An estimate that has not been checked against
observation is not used.
"""

from __future__ import annotations

import glob
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.seasons import phases, seasons_covered

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

PRIMARY_SOURCE = "open_meteo_era5"

# Base temperature for growing degree days. See module docstring.
GDD_BASE_C = 10.0

# Weinberger chill hours: hours at or below this temperature. 7.2 C is 45 F, the
# threshold the model was defined on.
CHILL_THRESHOLD_C = 7.2

# A dry day for dry-spell purposes. Not zero: reanalysis produces many days of
# trace precipitation that a rain gauge would record as nil.
DRY_DAY_MM = 1.0

# Hour of daily minimum and maximum, for the sine interpolation. Minimum near
# sunrise, maximum mid-afternoon.
HOUR_MIN, HOUR_MAX = 6, 14


@dataclass(frozen=True)
class FeatureSpec:
    """Which features are built, and what each is called in the output."""

    gdd_base: float = GDD_BASE_C
    chill_threshold: float = CHILL_THRESHOLD_C
    dry_day_mm: float = DRY_DAY_MM


def load_daily(source: str = PRIMARY_SOURCE, raw_dir: Path = RAW) -> pd.DataFrame:
    """Every reanalysis day for one source, all places."""
    paths = sorted(glob.glob(str(raw_dir / "reanalysis_*.csv")))
    if not paths:
        raise FileNotFoundError(f"No reanalysis files in {raw_dir}.")
    frames = (pd.read_csv(p, parse_dates=["date"]) for p in paths)
    daily = pd.concat(frames, ignore_index=True)
    daily = daily[daily.source == source].copy()
    if daily.empty:
        raise ValueError(f"No rows for source {source!r}.")
    return daily.sort_values(["place", "date"]).reset_index(drop=True)


def hourly_from_daily(tmin: np.ndarray, tmax: np.ndarray) -> np.ndarray:
    """Estimate 24 hourly temperatures per day from the daily range.

    Two-piece sine: rising from the minimum at 06:00 to the maximum at 14:00,
    falling from the maximum back to the next minimum. Returns shape (days, 24).

    This is an approximation and is treated as one, see src/chill_validation.py,
    which measures its error against real hourly observations before any chill
    feature built on it is used.
    """
    hours = np.arange(24)
    mean = (tmax + tmin) / 2.0
    amplitude = (tmax - tmin) / 2.0

    # Fraction of the way through each leg, as an angle.
    rising = (hours >= HOUR_MIN) & (hours <= HOUR_MAX)
    angle = np.empty(24, dtype=float)
    angle[rising] = np.pi * (hours[rising] - HOUR_MIN) / (HOUR_MAX - HOUR_MIN) - np.pi / 2
    falling = ~rising
    hours_since_max = (hours[falling] - HOUR_MAX) % 24
    span = 24 - (HOUR_MAX - HOUR_MIN)
    angle[falling] = np.pi / 2 + np.pi * hours_since_max / span

    return mean[:, None] + amplitude[:, None] * np.sin(angle)[None, :]


def chill_hours(tmin: np.ndarray, tmax: np.ndarray, threshold: float) -> np.ndarray:
    """Hours at or below the threshold, per day, from estimated hourly temps."""
    hourly = hourly_from_daily(tmin, tmax)
    return (hourly <= threshold).sum(axis=1).astype(float)


def longest_dry_spell(rain_mm: pd.Series, dry_day_mm: float) -> int:
    """Longest consecutive run of days below the dry-day threshold."""
    dry = (rain_mm < dry_day_mm).to_numpy()
    if not dry.any():
        return 0
    # Run lengths of True via cumulative reset.
    longest = current = 0
    for is_dry in dry:
        current = current + 1 if is_dry else 0
        longest = max(longest, current)
    return longest


def _phase_features(window: pd.DataFrame, spec: FeatureSpec) -> dict[str, float]:
    """Features for one place, one season, one phase."""
    tmax = window.tmax_c.to_numpy(dtype=float)
    tmin = window.tmin_c.to_numpy(dtype=float)
    mean_daily = (tmax + tmin) / 2.0

    return {
        "days": float(len(window)),
        "gdd": float(np.clip(mean_daily - spec.gdd_base, 0, None).sum()),
        "chill_hours": float(chill_hours(tmin, tmax, spec.chill_threshold).sum()),
        "rain_mm": float(window.rain_mm.sum()),
        "rain_days": float((window.rain_mm >= spec.dry_day_mm).sum()),
        "longest_dry_spell_days": float(longest_dry_spell(window.rain_mm, spec.dry_day_mm)),
        "sunshine_hours": float(window.sunshine_hours.sum()),
        "tmean_c": float(mean_daily.mean()),
        "tmax_mean_c": float(tmax.mean()),
        "tmin_mean_c": float(tmin.mean()),
        "soil_temp_c": float(window.soil_temp_c.mean()),
    }


def build_features(
    daily: pd.DataFrame | None = None, spec: FeatureSpec | None = None
) -> pd.DataFrame:
    """One row per place, season and phase, plus a whole-season row.

    A season is built only when its full window is covered. A truncated window
    would produce a degree-day total that reads as a cool season rather than as a
    missing one, the same failure mode `seasons_covered` exists to prevent.
    """
    daily = daily if daily is not None else load_daily()
    spec = spec or FeatureSpec()

    first, last = daily.date.min().date(), daily.date.max().date()
    available = seasons_covered(first, last)

    rows = []
    for place, place_days in daily.groupby("place"):
        indexed = place_days.set_index("date").sort_index()
        for season in available:
            season_phases = phases(season)
            whole_start = season_phases[0].start
            whole_end = season_phases[-1].end
            whole = indexed.loc[str(whole_start):str(whole_end)]
            if whole.empty:
                continue

            for phase in season_phases:
                window = indexed.loc[str(phase.start):str(phase.end)]
                if window.empty:
                    continue
                rows.append(
                    {
                        "place": place,
                        "season_end_year": season,
                        "phase": phase.name,
                        "expected_days": phase.days,
                        **_phase_features(window, spec),
                    }
                )

            rows.append(
                {
                    "place": place,
                    "season_end_year": season,
                    "phase": "whole_season",
                    "expected_days": (whole_end - whole_start).days + 1,
                    **_phase_features(whole, spec),
                }
            )

    columns = [
        "place", "season_end_year", "phase", "expected_days", "days", "gdd",
        "chill_hours", "rain_mm", "rain_days", "longest_dry_spell_days",
        "sunshine_hours", "tmean_c", "tmax_mean_c", "tmin_mean_c", "soil_temp_c",
        "complete", "gdd_base_c", "chill_threshold_c",
    ]
    if not rows:
        # No season's window is fully covered. An empty frame with the right
        # shape, not a crash and not a partial one: a caller filtering on
        # `complete` should get zero rows, not an AttributeError.
        return pd.DataFrame(columns=columns)

    features = pd.DataFrame(rows)
    # A phase missing days is flagged, never silently aggregated as if complete.
    features["complete"] = features.days >= features.expected_days
    features["gdd_base_c"] = spec.gdd_base
    features["chill_threshold_c"] = spec.chill_threshold
    return features[columns]


def to_wide(features: pd.DataFrame) -> pd.DataFrame:
    """One row per place and season, phase names folded into column names."""
    value_cols = [
        "gdd", "chill_hours", "rain_mm", "rain_days", "longest_dry_spell_days",
        "sunshine_hours", "tmean_c", "tmax_mean_c", "tmin_mean_c", "soil_temp_c",
    ]
    wide = features.pivot_table(
        index=["place", "season_end_year"], columns="phase", values=value_cols
    )
    wide.columns = [f"{phase}__{metric}" for metric, phase in wide.columns]
    return wide.sort_index(axis=1).reset_index()


if __name__ == "__main__":
    features = build_features()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    features.to_parquet(PROCESSED / "climate_features_long.parquet")
    wide = to_wide(features)
    wide.to_parquet(PROCESSED / "climate_features.parquet")

    print(f"{len(features):,} rows: {features.place.nunique()} places x "
          f"{features.season_end_year.nunique()} seasons x "
          f"{features.phase.nunique()} phases")
    print(f"seasons {features.season_end_year.min()}-{features.season_end_year.max()}")
    incomplete = features[~features.complete]
    print(f"incomplete phases: {len(incomplete)}")
    if not incomplete.empty:
        print(incomplete[["place", "season_end_year", "phase", "days", "expected_days"]]
              .head(10).to_string(index=False))

    bop = features[
        features.place.isin(["Te Puke", "Tauranga", "Katikati", "Waihi", "Whakatane", "Opotiki"])
        & (features.phase == "whole_season")
    ]
    print("\nBay of Plenty, whole-season GDD (base 10 C):")
    print(bop.pivot_table(index="place", columns="season_end_year", values="gdd")
          .to_string(float_format=lambda v: f"{v:,.0f}"))
    print("\nBay of Plenty, winter chill hours (<= 7.2 C, estimated):")
    chill = features[
        features.place.isin(["Te Puke", "Tauranga", "Katikati", "Waihi", "Whakatane", "Opotiki"])
        & (features.phase == "winter_chill")
    ]
    print(chill.pivot_table(index="place", columns="season_end_year", values="chill_hours")
          .to_string(float_format=lambda v: f"{v:,.0f}"))
    print(f"\nwritten -> {PROCESSED / 'climate_features.parquet'}")
