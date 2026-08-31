"""Open, keyless climate sources for the growing-season feature build.

Two independent gridded reanalysis products are pulled for every point, on
purpose. They disagree, sometimes substantially, and the disagreement is the
honest measure of how much a regional climate feature can be trusted. Neither
is a station observation: see docs/DECISIONS.md for why they are used and what
they cost us.

Neither API requires registration, a key, or an approval wait.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import pandas as pd
import requests

OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"

NASA_FILL = -999.0

# Sample points, one per horticultural district, chosen to sit on the growing
# flats rather than the surrounding hills. Coarse-grid products average over
# terrain, so an inland/upland point biases minimum temperature downward and
# corrupts the frost-day feature. Provenance for each point is recorded in
# docs/DATA_SOURCES.md.
POINTS: dict[str, tuple[float, float]] = {
    "Te Puke":       (-37.79, 176.32),
    "Tauranga":      (-37.69, 176.17),
    # Moved 2026-08-27 from (-37.55, 175.92), which sat at 1 m DEM elevation on
    # the Tauranga Harbour margin rather than on the orchard plain. The new point
    # is at roughly 42 m on the flats inland of the estuary. Chosen on
    # geographic grounds, orchards are on the plain, not the tideline; and not
    # on whether it produced an expected temperature. The effect is small
    # (about -0.3 C on winter minima) and does not explain the residual anomaly
    # recorded as E15 in docs/ISSUES.md.
    "Katikati":      (-37.58, 175.90),
    # Added 2026-08-27 to complete the six Bay of Plenty districts Zespri
    # reports production for. See src/regional_production.py.
    "Waihi":         (-37.39, 175.83),
    "Whakatane":     (-37.95, 176.98),
    "Opotiki":       (-38.01, 177.28),
    "Gisborne":      (-38.66, 177.98),
    "Hastings":      (-39.64, 176.85),
    "Kerikeri":      (-35.23, 173.95),
    "Hamilton":      (-37.79, 175.28),
    "Motueka":       (-41.11, 173.01),
    "Blenheim":      (-41.51, 173.96),
    "Cromwell":      (-45.04, 169.20),
    "Christchurch":  (-43.49, 172.53),
}


@dataclass(frozen=True)
class Pull:
    """What was asked for, so a saved file can always be traced back."""

    place: str
    lat: float
    lon: float
    start: str  # YYYY-MM-DD
    end: str    # YYYY-MM-DD


def _require_ok(response: requests.Response, source: str) -> dict:
    """Fail loudly. A silent empty frame here becomes a silent gap downstream."""
    if response.status_code != 200:
        raise RuntimeError(
            f"{source} returned HTTP {response.status_code} for {response.url}\n"
            f"{response.text[:400]}"
        )
    return response.json()


def fetch_open_meteo(pull: Pull, timeout: int = 120) -> pd.DataFrame:
    """ERA5-family reanalysis. Has sunshine duration and soil temperature."""
    params = {
        "latitude": pull.lat,
        "longitude": pull.lon,
        "start_date": pull.start,
        "end_date": pull.end,
        "daily": ",".join(
            [
                "temperature_2m_max",
                "temperature_2m_min",
                "temperature_2m_mean",
                "precipitation_sum",
                "sunshine_duration",
                "soil_temperature_0_to_7cm_mean",
            ]
        ),
        "timezone": "Pacific/Auckland",
    }
    payload = _require_ok(
        requests.get(OPEN_METEO_URL, params=params, timeout=timeout), "open-meteo"
    )

    df = pd.DataFrame(payload["daily"]).rename(
        columns={
            "time": "date",
            "temperature_2m_max": "tmax_c",
            "temperature_2m_min": "tmin_c",
            "temperature_2m_mean": "tmean_c",
            "precipitation_sum": "rain_mm",
            "soil_temperature_0_to_7cm_mean": "soil_temp_c",
        }
    )
    df["date"] = pd.to_datetime(df["date"])
    # API returns seconds; every other sunshine figure in this project is hours.
    df["sunshine_hours"] = df.pop("sunshine_duration") / 3600.0

    df["source"] = "open_meteo_era5"
    df["place"] = pull.place
    df["req_lat"], df["req_lon"] = pull.lat, pull.lon
    df["grid_lat"] = payload["latitude"]
    df["grid_lon"] = payload["longitude"]
    df["grid_elevation_m"] = payload.get("elevation")
    return df


def fetch_nasa_power(pull: Pull, timeout: int = 120) -> pd.DataFrame:
    """MERRA-2 based agroclimatology. Coarser grid; no sunshine-hours variable.

    ALLSKY_SFC_SW_DWN is downward shortwave irradiance in MJ/m2/day. It is NOT
    sunshine hours and must never be joined to or averaged with the Open-Meteo
    sunshine column.
    """
    params = {
        "parameters": "T2M_MAX,T2M_MIN,T2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN,TS",
        "community": "AG",
        "longitude": pull.lon,
        "latitude": pull.lat,
        "start": pull.start.replace("-", ""),
        "end": pull.end.replace("-", ""),
        "format": "JSON",
    }
    payload = _require_ok(
        requests.get(NASA_POWER_URL, params=params, timeout=timeout), "nasa-power"
    )

    df = pd.DataFrame(payload["properties"]["parameter"])
    df.index = pd.to_datetime(df.index, format="%Y%m%d")
    df = df.rename_axis("date").reset_index()
    df = df.rename(
        columns={
            "T2M_MAX": "tmax_c",
            "T2M_MIN": "tmin_c",
            "T2M": "tmean_c",
            "PRECTOTCORR": "rain_mm",
            "ALLSKY_SFC_SW_DWN": "shortwave_mj_m2",
            "TS": "skin_temp_c",
        }
    )

    # -999 is POWER's fill value. Flag it, never drop the row: a missing day is
    # information about coverage and has to survive into the quality flags.
    measured = ["tmax_c", "tmin_c", "tmean_c", "rain_mm", "shortwave_mj_m2", "skin_temp_c"]
    fill_mask = df[measured].eq(NASA_FILL)
    df["n_fill_values"] = fill_mask.sum(axis=1)
    df[measured] = df[measured].mask(fill_mask)

    lon, lat, elev = payload["geometry"]["coordinates"]
    df["source"] = "nasa_power_merra2"
    df["place"] = pull.place
    df["req_lat"], df["req_lon"] = pull.lat, pull.lon
    df["grid_lat"], df["grid_lon"] = lat, lon
    df["grid_elevation_m"] = elev
    return df


def pull_all(
    start: str,
    end: str,
    places: dict[str, tuple[float, float]] | None = None,
    pause_s: float = 1.0,
) -> pd.DataFrame:
    """Both sources, every point, one long frame. Courtesy pause between calls."""
    places = places or POINTS
    frames: list[pd.DataFrame] = []
    for place, (lat, lon) in places.items():
        pull = Pull(place, lat, lon, start, end)
        for fetch in (fetch_open_meteo, fetch_nasa_power):
            frames.append(fetch(pull))
            time.sleep(pause_s)
    return pd.concat(frames, ignore_index=True)
