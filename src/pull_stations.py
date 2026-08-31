"""Pull NOAA ISD station observations into data/raw/. One CSV per place."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.station_sources import NO_STATION, STATIONS, fetch_station_daily

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
START_YEAR, END_YEAR = 2014, 2026


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for st in STATIONS:
        df = fetch_station_daily(st, START_YEAR, END_YEAR)
        if df.empty:
            print(f"  EMPTY {st.place:<14} {st.name}")
            continue
        slug = st.place.lower().replace(" ", "_")
        path = RAW / f"station_isd_{slug}.csv"
        df.to_csv(path, index=False)
        rows.append(
            {
                "place": st.place,
                "station": st.name,
                "quality": st.match_quality,
                "km": st.match_km,
                "days": len(df),
                "first": df.date.min().date(),
                "last": df.date.max().date(),
                "sparse_days": int(df.sparse_day.sum()),
                "median_obs_per_day": int(df.n_obs.median()),
            }
        )
        print(f"  ok    {st.place:<14} {len(df):>5} days  {st.name}")

    for place in NO_STATION:
        print(f"  NONE  {place:<14} no usable ISD station, remains a gap")

    print("\n" + pd.DataFrame(rows).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
