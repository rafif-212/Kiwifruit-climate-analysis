"""Download the published horticulture PDFs into data/raw/.

The host returns HTTP 200 with a 68 KB HTML error page for URLs that do not
exist, so status code alone proves nothing. Every download is checked for the
%PDF magic bytes and a plausible size before it is kept, and anything that fails
is reported as missing rather than written to disk.
"""

from __future__ import annotations

import sys
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "documents"

# Minimum plausible size for a real Fresh Facts edition. The soft-404 page is
# about 68 KB, so anything under this is the error page, not a report.
MIN_PDF_BYTES = 300_000

BASE = "https://unitedfresh.co.nz/assets/site/"

# Fresh Facts, Plant & Food Research / United Fresh. Editions confirmed present
# on the index page at freshfacts.co.nz as at 2026-08-26.
FRESH_FACTS: dict[str, str] = {
    "2015": BASE + "Fresh-Facts-2015.pdf",
    "2016": BASE + "Fresh-Facts-2016.pdf",
    "2017": BASE + "Fresh-Facts-2017.pdf",
    "2018": BASE + "Fresh-Facts-2018.pdf",
    "2019": BASE + "Fresh-Facts-2019.pdf",
    "2020": BASE + "Fresh-Facts-2020.pdf",
    "2021": BASE + "Fresh-Facts-2021.pdf",
    "2023": BASE + "images/images/Fresh-Facts-%E2%80%93-December-2023.pdf",
    "2024": BASE + "Fresh-Facts-2024-%E2%80%93-Online-Version.pdf",
    "2025": BASE + "Fresh-Facts-2025-%E2%80%93-Online-Version-%E2%80%93-28.10.25.pdf",
}

# No 2022 edition is published on the index. Probing the obvious URL patterns
# returned the soft-404 page every time. Treated as a genuine gap in the source,
# not as a fetch failure: see docs/DATA_GAPS.md.
KNOWN_MISSING = ("2022",)

# Zespri Group annual reports. Fresh Facts names these as the source for its
# kiwifruit sector table, so they are the primary record behind the figures
# already extracted. They matter because Fresh Facts stopped publishing yield in
# trays per hectare after season 2020; the primary source should carry the
# submitted-tray and producing-hectare figures needed to continue that series on
# an unchanged basis. Keyed by the season the report covers (year it ends).
ZESPRI_BASE = "https://www.zespri.com/content/dam/zespri/nz/publications/annual-reports/"
ZESPRI_REPORTS: dict[str, str] = {
    "2018": ZESPRI_BASE + "Annual-Report-2017-18.pdf",
    "2019": ZESPRI_BASE + "Annual-Report-2018-19.pdf",
    "2020": ZESPRI_BASE + "Annual-Report-2019-20.pdf",
    "2021": ZESPRI_BASE + "Annual_Report_2020_21.pdf",
    "2022": ZESPRI_BASE + "Zespri-Annual-Report-2021-22.pdf",
    "2023": ZESPRI_BASE + "Zespri-Annual-Report-2022-23.pdf",
    "2024": ZESPRI_BASE + "Zespri-Annual-Report-2023-24.pdf",
    "2025": ZESPRI_BASE + "Zespri-Annual-Report-2024-25.pdf",
    "2026": ZESPRI_BASE + "Zespri-Annual-Report-2025-26.pdf",
}


def download_pdf(url: str, dest: Path, timeout: int = 180) -> tuple[bool, str]:
    """Fetch and validate. Returns (kept, note). Nothing invalid is written."""
    try:
        r = requests.get(url, timeout=timeout)
    except requests.RequestException as exc:
        return False, f"request failed: {exc}"

    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    if not r.content.startswith(b"%PDF"):
        return False, f"not a PDF (got {len(r.content):,} bytes, likely the 404 page)"
    if len(r.content) < MIN_PDF_BYTES:
        return False, f"PDF but implausibly small ({len(r.content):,} bytes)"

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return True, f"{len(r.content):,} bytes"


def main() -> int:
    kept, missing = 0, []
    for year, url in FRESH_FACTS.items():
        dest = RAW / f"freshfacts_{year}.pdf"
        ok, note = download_pdf(url, dest)
        print(f"  {'ok  ' if ok else 'MISS'} freshfacts_{year}.pdf  {note}")
        if ok:
            kept += 1
        else:
            missing.append(year)

    for year in KNOWN_MISSING:
        print(f"  GAP  freshfacts_{year}.pdf  no edition published at any probed URL")

    print(f"\n{kept} of {len(FRESH_FACTS)} Fresh Facts editions downloaded to {RAW}\n")

    z_kept, z_missing = 0, []
    for season, url in ZESPRI_REPORTS.items():
        dest = RAW / f"zespri_annual_{season}.pdf"
        ok, note = download_pdf(url, dest)
        print(f"  {'ok  ' if ok else 'MISS'} zespri_annual_{season}.pdf  {note}")
        if ok:
            z_kept += 1
        else:
            z_missing.append(season)

    print(f"\n{z_kept} of {len(ZESPRI_REPORTS)} Zespri annual reports downloaded")
    if missing or z_missing:
        print(f"unexpectedly missing: freshfacts {missing}, zespri {z_missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
