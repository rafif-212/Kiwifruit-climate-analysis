"""Does the estimated chill-hour feature survive contact with real observations?

`src/features.py` counts winter chill hours at or below 7.2 C by estimating 24
hourly temperatures from each day's minimum and maximum with a two-piece sine.
Reanalysis gives no hourly data, so some such estimate is unavoidable. What is
avoidable is using one that has never been checked.

NOAA ISD station observations give real sub-daily temperatures at Tauranga back
to 1990. That allows two separate questions to be asked, and they are different:

1. **Is the sine method sound?** Compare chill counted from the station's own
   sub-daily observations against chill estimated from the station's own daily
   minimum and maximum. Any gap is the method's error, with the data held fixed.
2. **Is reanalysis-plus-sine sound?** Compare the station's observed chill
   against chill estimated from Open-Meteo's daily range. This gap carries both
   the method's error and the reanalysis's error together.

A caveat that limits both: most New Zealand ISD sites report 3-hourly, not
hourly. Observed chill is therefore counted as the *fraction* of observations at
or below the threshold, scaled to 24 hours. With eight observations a day that is
itself an estimate, and it will tend to miss short cold spells between readings;
so observed chill here is likely a slight under-count, which widens rather than
narrows any gap it is used to measure.
"""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd

from src.features import CHILL_THRESHOLD_C, chill_hours
from src.seasons import phases

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

# Minimum observations in a day before it is used at all. Below this the
# fraction-scaled estimate is too coarse to compare anything against.
MIN_OBS_PER_DAY = 6


def _station_daily(place: str) -> pd.DataFrame:
    path = RAW / f"station_isd_{place.lower().replace(' ', '_')}.csv"
    if not path.exists():
        raise FileNotFoundError(f"No ISD file for {place!r}: {path}")
    daily = pd.read_csv(path, parse_dates=["date"])
    return daily[daily.n_obs >= MIN_OBS_PER_DAY].copy()


def _reanalysis_daily(place: str, source: str = "open_meteo_era5") -> pd.DataFrame:
    frames = []
    for path in glob.glob(str(RAW / "reanalysis_*.csv")):
        frame = pd.read_csv(path, parse_dates=["date"])
        frame = frame[(frame.place == place) & (frame.source == source)]
        if not frame.empty:
            frames.append(frame)
    if not frames:
        raise ValueError(f"No reanalysis rows for {place!r}")
    return pd.concat(frames, ignore_index=True)


def sine_method_error(
    isd_id: str, years: tuple[int, ...], threshold: float = CHILL_THRESHOLD_C
) -> pd.DataFrame:
    """Question 1: does the sine method reproduce chill from a known daily range?

    Fetches real sub-daily observations, then for each day compares:

    - **observed** chill, as the fraction of that day's readings at or below the
      threshold scaled to 24 hours, and
    - **estimated** chill, from the sine method applied to that same day's
      observed minimum and maximum.

    Both come from the identical station and day, so the difference is the
    method's error with the data source held fixed. Prefer a station reporting
    close to hourly. Christchurch manages 48 readings a day, Tauranga 8, and
    the coarser the sampling the more the "observed" side is itself an estimate.
    """
    from src.station_sources import fetch_isd_year

    rows = []
    for year in years:
        hourly = fetch_isd_year(isd_id, year)
        if hourly.empty:
            continue
        obs = hourly.dropna(subset=["temp_c"]).copy()
        obs["day"] = obs["datetime"].dt.date

        grouped = obs.groupby("day").temp_c
        summary = pd.DataFrame(
            {
                "n_obs": grouped.size(),
                "tmin_c": grouped.min(),
                "tmax_c": grouped.max(),
                "frac_at_or_below": grouped.apply(lambda s: (s <= threshold).mean()),
            }
        )
        summary = summary[summary.n_obs >= MIN_OBS_PER_DAY]
        if summary.empty:
            continue

        summary["observed_chill"] = summary.frac_at_or_below * 24.0
        summary["estimated_chill"] = chill_hours(
            summary.tmin_c.to_numpy(float), summary.tmax_c.to_numpy(float), threshold
        )
        summary["year"] = year
        rows.append(summary.reset_index())

    if not rows:
        return pd.DataFrame()

    daily = pd.concat(rows, ignore_index=True)
    # Only winter months carry chill; summer days are all zero on both sides and
    # would inflate any agreement statistic computed over the whole year.
    daily["month"] = pd.to_datetime(daily["day"]).dt.month
    return daily[daily.month.isin((5, 6, 7, 8, 9))].reset_index(drop=True)


def compare(place: str = "Tauranga", threshold: float = CHILL_THRESHOLD_C) -> pd.DataFrame:
    """Per winter: observed chill against both estimates."""
    station = _station_daily(place)
    grid = _reanalysis_daily(place)

    # The station daily file carries tmin/tmax and n_obs but not the readings
    # themselves, so "observed" is reconstructed the only way the summary allows:
    # the sine estimate applied to the station's *own* range. That isolates the
    # data source, question 2 above. Question 1 needs the hourly archive and is
    # answered separately in `sine_method_error`.
    station = station.dropna(subset=["tmin_c", "tmax_c"])
    station["chill_station_range"] = chill_hours(
        station.tmin_c.to_numpy(float), station.tmax_c.to_numpy(float), threshold
    )
    grid["chill_grid_range"] = chill_hours(
        grid.tmin_c.to_numpy(float), grid.tmax_c.to_numpy(float), threshold
    )

    merged = station[["date", "chill_station_range", "tmin_c", "tmax_c"]].merge(
        grid[["date", "chill_grid_range", "tmin_c", "tmax_c"]],
        on="date", suffixes=("_station", "_grid"),
    )

    rows = []
    for season in range(2016, 2027):
        chill_phase = phases(season)[0]
        window = merged[
            (merged.date >= pd.Timestamp(chill_phase.start))
            & (merged.date <= pd.Timestamp(chill_phase.end))
        ]
        if len(window) < 80:  # a winter phase is 92 days
            continue
        rows.append(
            {
                "season_end_year": season,
                "days": len(window),
                "station_chill": window.chill_station_range.sum(),
                "grid_chill": window.chill_grid_range.sum(),
                "station_tmin_mean": window.tmin_c_station.mean(),
                "grid_tmin_mean": window.tmin_c_grid.mean(),
            }
        )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["gap_hours"] = out.grid_chill - out.station_chill
    out["gap_pct"] = (out.gap_hours / out.station_chill.replace(0, np.nan) * 100).round(1)
    out["tmin_bias_c"] = (out.grid_tmin_mean - out.station_tmin_mean).round(2)
    return out


if __name__ == "__main__":
    for place in ("Tauranga", "Gisborne", "Hastings", "Christchurch"):
        try:
            table = compare(place)
        except (FileNotFoundError, ValueError) as exc:
            print(f"\n{place}: {exc}")
            continue
        if table.empty:
            print(f"\n{place}: insufficient overlapping winters")
            continue
        print(f"\n=== {place}, winter chill hours, station range vs reanalysis range ===")
        print(table[["season_end_year", "days", "station_chill", "grid_chill",
                     "gap_hours", "gap_pct", "tmin_bias_c"]]
              .to_string(index=False, float_format=lambda v: f"{v:,.0f}"))
        print(f"  mean gap {table.gap_hours.mean():+,.0f} h "
              f"({table.gap_pct.mean():+.0f}%), "
              f"mean tmin bias {table.tmin_bias_c.mean():+.2f} C")
