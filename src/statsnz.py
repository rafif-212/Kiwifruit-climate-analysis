"""Stats NZ Aotearoa Data Explorer (ADE) SDMX API.

The structure catalogue is public, but every *data* query needs a subscription
key. Get one free at https://portal.apis.stats.govt.nz/ (Explore APIs ->
subscribe to Aotearoa Data Explorer). The gateway advertises the requirement
itself: an unauthenticated data call returns

    401  www-authenticate: AzureApiManagementKey
         realm="https://apis.stats.govt.nz/ade-api"
         name="Ocp-Apim-Subscription-Key" type="header"

The key lives in .env, never in code. See rule 5 of docs/METHODOLOGY.md.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import requests

BASE = "https://api.data.stats.govt.nz/rest"
KEY_ENV = "STATS_NZ_API_KEY"
KEY_HEADER = "Ocp-Apim-Subscription-Key"

# Horticulture by Regional Council, planted area by crop and region.
HORTICULTURE_FLOW = "AGR_AGR_002"


class MissingCredential(RuntimeError):
    """Raised loudly rather than falling back to an unauthenticated request."""


def _key() -> str:
    key = os.environ.get(KEY_ENV)
    if not key:
        raise MissingCredential(
            f"{KEY_ENV} is not set. Copy .env.example to .env and add a key from "
            "https://portal.apis.stats.govt.nz/ (Explore APIs -> Aotearoa Data "
            "Explorer -> Subscribe). Do not commit .env."
        )
    return key


def fetch_dataflow(
    flow: str = HORTICULTURE_FLOW,
    agency: str = "STATSNZ",
    version: str = "1.0",
    timeout: int = 180,
) -> pd.DataFrame:
    """One dataflow as a labelled CSV frame. Fails loudly on 401 and on 404."""
    url = f"{BASE}/data/{agency},{flow},{version}/all/"
    r = requests.get(
        url,
        params={"format": "csvfilewithlabels"},
        headers={KEY_HEADER: _key()},
        timeout=timeout,
    )
    if r.status_code == 401:
        raise MissingCredential(
            f"{KEY_ENV} was rejected by the ADE gateway (401). Check the key is "
            "current and that the subscription covers the Aotearoa Data Explorer "
            "product."
        )
    if r.status_code != 200:
        raise RuntimeError(f"ADE returned HTTP {r.status_code} for {url}\n{r.text[:400]}")

    from io import StringIO

    return pd.read_csv(StringIO(r.text))


def save_dataflow(flow: str = HORTICULTURE_FLOW, raw_dir: Path | None = None) -> Path:
    """Fetch and write to data/raw/. Returns the path written."""
    raw_dir = raw_dir or Path(__file__).resolve().parents[1] / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    df = fetch_dataflow(flow)
    path = raw_dir / f"statsnz_{flow.lower()}.csv"
    df.to_csv(path, index=False)
    return path


if __name__ == "__main__":
    try:
        out = save_dataflow()
    except MissingCredential as exc:
        raise SystemExit(f"\n{exc}\n")
    print(f"written -> {out}")
