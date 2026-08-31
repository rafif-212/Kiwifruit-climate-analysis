"""Pull the open reanalysis climate backbone into data/raw/.

One CSV per source per place. Raw means raw: nothing is cleaned, deduplicated or
interpolated here. Any failure is reported and re-raised at the end rather than
being skipped quietly, because a missing place would otherwise show up much later
as an unexplained absence in the feature table.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.climate_sources import POINTS, Pull, fetch_nasa_power, fetch_open_meteo

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

# Starts a full winter before the first analysed season so that winter chill
# accumulation preceding the 2015/16 season is available. See src/seasons.py.
START = "2014-06-01"
END = "2026-08-20"

FETCHERS = {"open_meteo": fetch_open_meteo, "nasa_power": fetch_nasa_power}


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    rows: list[dict] = []

    for place, (lat, lon) in POINTS.items():
        pull = Pull(place, lat, lon, START, END)
        for tag, fetch in FETCHERS.items():
            slug = place.lower().replace(" ", "_").replace("'", "")
            path = RAW / f"reanalysis_{tag}_{slug}.csv"
            try:
                df = fetch(pull)
            except Exception as exc:  # noqa: BLE001 - reported, then re-raised below
                failures.append(f"{tag}/{place}: {exc}")
                print(f"  FAIL {tag:<11} {place:<14} {exc}")
                continue

            df.to_csv(path, index=False)
            rows.append(
                {
                    "source": tag,
                    "place": place,
                    "rows": len(df),
                    "first": df["date"].min().date(),
                    "last": df["date"].max().date(),
                    "elev_m": df["grid_elevation_m"].iloc[0],
                    "file": path.name,
                }
            )
            print(f"  ok   {tag:<11} {place:<14} {len(df):>5} rows -> {path.name}")

    summary = pd.DataFrame(rows)
    print("\n" + summary.to_string(index=False))

    if failures:
        raise RuntimeError("pulls failed:\n" + "\n".join(failures))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
