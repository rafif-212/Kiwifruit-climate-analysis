"""Validate reanalysis temperature against NOAA ISD station observations.

The question this answers is narrow and important: reanalysis tracks day-to-day
temperature well, but does it get the cold tail right? Growing degree days is an
integral of the middle of the distribution. Frost days is a count of threshold
crossings in the tail. Those are not the same ask, and a product can be fit for
one and unfit for the other.
"""

from __future__ import annotations

import glob
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

# ISD's archive currently ends here; reanalysis runs later. Comparisons are made
# only on days both sources cover, so the window is set by the shorter one.
DEFAULT_START = "2015-01-01"
DEFAULT_END = "2025-08-24"


def _load(pattern: str) -> pd.DataFrame:
    paths = sorted(glob.glob(str(RAW / pattern)))
    if not paths:
        raise FileNotFoundError(f"No files matching {pattern} in {RAW}.")
    return pd.concat(
        (pd.read_csv(p, parse_dates=["date"]) for p in paths), ignore_index=True
    )


def validate_frost(
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    frost_threshold_c: float = 0.0,
) -> pd.DataFrame:
    """Frost days per year: observed, versus each reanalysis product.

    Sparse station days are excluded from both sides of the comparison, not just
    the station side, so the two are always counted over identical calendars.
    """
    stations = _load("station_isd_*.csv")
    reanalysis = _load("reanalysis_*.csv")

    in_window = lambda d: (d.date >= start) & (d.date <= end)  # noqa: E731
    stations = stations[in_window(stations) & ~stations.sparse_day]
    reanalysis = reanalysis[in_window(reanalysis)]

    rows = []
    for place, obs in stations.groupby("place"):
        years = len(obs) / 365.25
        record = {
            "place": place,
            "station": obs.station_name.iloc[0],
            "match_quality": obs.match_quality.iloc[0],
            "match_km": int(obs.match_km.iloc[0]),
            "station_days": len(obs),
            "observed_frost_yr": round((obs.tmin_c < frost_threshold_c).sum() / years, 1),
        }
        for source, label in (
            ("open_meteo_era5", "open_meteo"),
            ("nasa_power_merra2", "nasa_power"),
        ):
            grid = reanalysis[(reanalysis.place == place) & (reanalysis.source == source)]
            # Identical calendars on both sides.
            grid = grid[grid.date.isin(obs.date)]
            record[f"{label}_frost_yr"] = round(
                (grid.tmin_c < frost_threshold_c).sum() / years, 1
            )
            record[f"{label}_tmin_bias_c"] = round(
                grid.tmin_c.mean() - obs.tmin_c.mean(), 2
            )
            record[f"{label}_daily_corr"] = round(
                grid.set_index("date").tmin_c.corr(obs.set_index("date").tmin_c), 3
            )
        rows.append(record)

    out = pd.DataFrame(rows).sort_values("observed_frost_yr", ascending=False)
    out["om_undercount_x"] = (
        out.observed_frost_yr / out.open_meteo_frost_yr.clip(lower=0.1)
    ).round(1)
    return out.reset_index(drop=True)


if __name__ == "__main__":
    table = validate_frost()
    interim = ROOT / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    table.to_parquet(interim / "frost_validation.parquet")
    cols = [
        "place", "match_quality", "observed_frost_yr", "open_meteo_frost_yr",
        "nasa_power_frost_yr", "open_meteo_tmin_bias_c", "open_meteo_daily_corr",
    ]
    print(table[cols].to_string(index=False))
    print(f"\nwritten -> {interim / 'frost_validation.parquet'}")
