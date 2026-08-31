"""Compare the two reanalysis products against each other, per place.

This does not tell us which product is right. Two models can agree and both be
wrong. What it does tell us is where they disagree so much that no feature built
on the disputed variable can carry weight, which is a decision we can make before
NIWA station data arrives to adjudicate.
"""

from __future__ import annotations

import glob
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

OPEN_METEO = "open_meteo_era5"
NASA_POWER = "nasa_power_merra2"


def load_raw_reanalysis(raw_dir: Path = RAW) -> pd.DataFrame:
    """Every reanalysis CSV in data/raw/, stacked. No cleaning."""
    paths = sorted(glob.glob(str(raw_dir / "reanalysis_*.csv")))
    if not paths:
        raise FileNotFoundError(
            f"No reanalysis_*.csv in {raw_dir}. Run `python src/pull_climate.py` first."
        )
    return pd.concat(
        (pd.read_csv(p, parse_dates=["date"]) for p in paths), ignore_index=True
    )


def compare_sources(daily: pd.DataFrame, frost_threshold_c: float = 0.0) -> pd.DataFrame:
    """One row per place, quantifying how far the two products diverge.

    `frost_threshold_c` is applied to daily minimum air temperature. Note that a
    screen minimum of 0 C is not the same thing as a damaging frost at canopy
    height; the count is a proxy and is treated as one.
    """
    wide = (
        daily[daily.source == OPEN_METEO]
        .set_index(["place", "date"])
        .join(
            daily[daily.source == NASA_POWER].set_index(["place", "date"]),
            lsuffix="_om",
            rsuffix="_np",
            how="inner",
        )
    )
    if wide.empty:
        raise ValueError("No overlapping place/date rows between the two sources.")

    years = wide.groupby(level="place").size() / 365.25
    by_place = wide.groupby(level="place")

    out = pd.DataFrame(
        {
            "days": by_place.size(),
            "elev_om_m": by_place.grid_elevation_m_om.first().round(0),
            "elev_np_m": by_place.grid_elevation_m_np.first().round(0),
            "rain_om_mm_yr": (by_place.rain_mm_om.sum() / years).round(0),
            "rain_np_mm_yr": (by_place.rain_mm_np.sum() / years).round(0),
            "tmin_om_c": by_place.tmin_c_om.mean().round(2),
            "tmin_np_c": by_place.tmin_c_np.mean().round(2),
            "frost_days_om": (wide.tmin_c_om < frost_threshold_c)
            .groupby(level="place")
            .sum(),
            "frost_days_np": (wide.tmin_c_np < frost_threshold_c)
            .groupby(level="place")
            .sum(),
        }
    )
    out["elev_gap_m"] = (out.elev_np_m - out.elev_om_m).astype(int)
    out["rain_disagreement_pct"] = (
        (out.rain_np_mm_yr / out.rain_om_mm_yr - 1) * 100
    ).round(0)
    out["tmin_bias_c"] = (out.tmin_np_c - out.tmin_om_c).round(2)
    # Ratio of the larger frost count to the smaller. 1.0 means agreement.
    lo = out[["frost_days_om", "frost_days_np"]].min(axis=1).clip(lower=1)
    hi = out[["frost_days_om", "frost_days_np"]].max(axis=1).clip(lower=1)
    out["frost_ratio"] = (hi / lo).round(1)
    return out.sort_values("elev_gap_m", ascending=False)


if __name__ == "__main__":
    table = compare_sources(load_raw_reanalysis())
    interim = ROOT / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    table.to_parquet(interim / "source_comparison.parquet")
    print(table.to_string())
    print(f"\nwritten -> {interim / 'source_comparison.parquet'}")
