"""Real station observations from NOAA's Integrated Surface Database.

Keyless, no registration. This exists because gridded reanalysis cannot resolve
radiative frost (see docs/DATA_GAPS.md), and frost is the mechanism a
climate-and-fruit analysis most needs to speak to.

Two honesty constraints are built into the data model rather than left to prose:

1. `match_km` and `match_quality` travel with every row, because most of these
   stations are not at the place they are standing in for. Te Puke's orchards are
   inland; the nearest station is on the Tauranga harbour front.
2. `n_obs` travels with every daily row. Most New Zealand ISD sites report
   3-hourly, not hourly, so a daily minimum can miss the true pre-dawn low. A
   daily minimum built from 8 observations is a weaker number than one built
   from 24 and must not be silently treated as equivalent.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

ISD_URL = "https://www.ncei.noaa.gov/data/global-hourly/access/{year}/{station}.csv"

# NCEI encodes missing temperature as +9999 in tenths of a degree.
ISD_MISSING = 9999


@dataclass(frozen=True)
class Station:
    """An ISD station standing in for one of our horticultural points."""

    place: str          # the POINTS key in src/climate_sources.py this serves
    isd_id: str         # USAF + WBAN, as the NCEI access path expects
    name: str
    lat: float
    lon: float
    elev_m: float
    first_year: int
    match_km: int       # approximate distance from the horticultural point
    match_quality: str  # exact | near | proxy | poor


# Distances are approximate great-circle, rounded. Quality is a judgement:
#   exact - the station is the point
#   near  - under ~25 km, similar elevation and aspect
#   proxy - same district, but a difference that matters for frost
#   poor  - usable only with the record short or the site materially different
STATIONS: tuple[Station, ...] = (
    Station("Tauranga", "93186099999", "TAURANGA", -37.672, 176.196, 4, 1990, 0, "exact"),
    Station("Te Puke", "93186099999", "TAURANGA", -37.672, 176.196, 4, 1990, 25, "proxy"),
    Station("Katikati", "93186099999", "TAURANGA", -37.672, 176.196, 4, 1990, 30, "proxy"),
    Station("Gisborne", "93292099999", "GISBORNE", -38.663, 177.978, 5, 1981, 2, "exact"),
    Station("Hastings", "93373099999", "NAPIER AERODROME AWS", -39.467, 176.867, 3, 1992, 20, "near"),
    Station("Kerikeri", "93021099999", "KERIKERI AERO AWS", -35.250, 173.900, 151, 2020, 5, "poor"),
    Station("Hamilton", "93173099999", "HAMILTON AWS", -37.850, 175.333, 53, 2021, 8, "poor"),
    Station("Motueka", "93546099999", "NELSON AERODROME AWS", -41.300, 173.200, 6, 1980, 35, "proxy"),
    Station("Cromwell", "93831099999", "QUEENSTOWN AERODROME", -45.017, 168.733, 358, 1995, 35, "proxy"),
    Station("Christchurch", "93780099999", "CHRISTCHURCH INTL", -43.489, 172.532, 38, 1953, 5, "exact"),
)

# Blenheim has no usable ISD station. NCEI lists BLENHEIM AERODROME (935770) with
# a single day of record in 2002. Marlborough therefore has no observed frost
# series and stays an open gap: see docs/DATA_GAPS.md.
NO_STATION = ("Blenheim",)


def fetch_isd_year(isd_id: str, year: int, timeout: int = 180) -> pd.DataFrame:
    """One station-year of hourly observations. Missing years return empty."""
    r = requests.get(ISD_URL.format(year=year, station=isd_id), timeout=timeout)
    if r.status_code == 404:
        return pd.DataFrame()
    if r.status_code != 200:
        raise RuntimeError(f"ISD returned HTTP {r.status_code} for {isd_id} {year}")

    from io import StringIO

    raw = pd.read_csv(StringIO(r.text), low_memory=False)
    if raw.empty or "TMP" not in raw.columns:
        return pd.DataFrame()

    # TMP is "+0123,1": air temperature in tenths of a degree C, then a quality code.
    parts = raw["TMP"].astype(str).str.split(",", expand=True)
    out = pd.DataFrame(
        {
            "datetime": pd.to_datetime(raw["DATE"], errors="coerce"),
            "temp_c": pd.to_numeric(parts[0], errors="coerce") / 10.0,
            "temp_qc": parts[1] if parts.shape[1] > 1 else None,
        }
    )
    out.loc[out["temp_c"].abs() >= ISD_MISSING / 10.0, "temp_c"] = pd.NA
    return out.dropna(subset=["datetime"])


def daily_from_hourly(hourly: pd.DataFrame, min_obs: int = 4) -> pd.DataFrame:
    """Collapse observations to daily extremes, carrying the observation count.

    `min_obs` only flags; it never drops. A day below the threshold stays in the
    frame with `sparse_day = True` so the exclusion decision is made once,
    visibly, downstream rather than silently here.
    """
    if hourly.empty:
        return pd.DataFrame()

    obs = hourly.dropna(subset=["temp_c"])
    daily = obs.groupby(obs["datetime"].dt.date).agg(
        tmin_c=("temp_c", "min"),
        tmax_c=("temp_c", "max"),
        tmean_c=("temp_c", "mean"),
        n_obs=("temp_c", "size"),
    )
    daily.index = pd.to_datetime(daily.index)
    daily = daily.rename_axis("date").reset_index()
    daily["sparse_day"] = daily["n_obs"] < min_obs
    daily["tmean_c"] = daily["tmean_c"].round(2)
    return daily


def fetch_station_daily(station: Station, start_year: int, end_year: int) -> pd.DataFrame:
    """Every available year for one station, as daily extremes with provenance."""
    frames = []
    for year in range(max(start_year, station.first_year), end_year + 1):
        daily = daily_from_hourly(fetch_isd_year(station.isd_id, year))
        if not daily.empty:
            frames.append(daily)
    if not frames:
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    out["source"] = "noaa_isd_station"
    out["place"] = station.place
    out["station_name"] = station.name
    out["station_id"] = station.isd_id
    out["station_elev_m"] = station.elev_m
    out["match_km"] = station.match_km
    out["match_quality"] = station.match_quality
    return out
