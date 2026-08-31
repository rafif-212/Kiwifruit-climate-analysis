"""Extract the New Zealand Kiwifruit Industry Statistics table from Zespri annual reports.

Fresh Facts names Zespri's annual reports as the source for its kiwifruit sector
table, so this is the primary record behind figures already extracted elsewhere in
this project. Going to it directly resolves two problems that Fresh Facts alone
could not:

1. **The yield series continues.** Fresh Facts stopped publishing yield in trays
   per hectare after season 2020. Zespri publishes `Production per hectare (trays
   submitted)` for every season, on exactly the basis Fresh Facts used, so the
   series runs unbroken from 2015/16 to 2024/25 without changing measure.
2. **Producing hectares can be checked against the publisher's own figure.** See
   docs/DECISIONS.md, 2026-08-27, for the defect this exposed in Fresh Facts.

Two structural differences from `src/freshfacts.py` are worth knowing. Seasons run
**descending** here, most recent first. And the column count varies by report,
seven or eight, so it is read from the header rather than assumed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "raw" / "documents"

SEASON = re.compile(r"^\d{4}/\d{2}$")
NUMBER = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")

# The page is identifiable by its heading plus a row only it carries.
PAGE_MARKERS = ("Kiwifruit Industry Statistics", "Producing hectares")

# Label patterns to canonical field names. "Trays sold" needs the lookahead: the
# row "Trays sold as a percentage of trays supplied" would otherwise match it and
# put percentages into a volume column.
ROWS: dict[str, tuple[re.Pattern[str], str]] = {
    "trays_submitted_k": (re.compile(r"^Trays submitted", re.I), "thousand trays"),
    "trays_supplied_k": (re.compile(r"^Trays supplied", re.I), "thousand trays"),
    "trays_sold_k": (re.compile(r"^Trays sold(?!\s+as a)", re.I), "thousand trays"),
    "yield_trays_per_ha": (re.compile(r"^Production per hectare", re.I), "trays/ha"),
    "producing_ha": (re.compile(r"^Producing hectares", re.I), "hectares"),
    "ogr_per_ha": (re.compile(r"^Orchard Gate Return per hectare", re.I), "NZD/ha"),
    # The trailing \d* consumes the footnote marker in "Number of producers2".
    # Without it the marker is read as the first cell and every season shifts.
    "growers": (re.compile(r"^Number of producers\d*", re.I), "count"),
}


def season_end_year(label: str) -> int | None:
    """"2020/21" -> 2021. Zespri's seasons end 31 March, as Fresh Facts' do."""
    if not SEASON.match(label.strip()):
        return None
    start, suffix = int(label[:4]), int(label[5:7])
    end = start - (start % 100) + suffix
    return end + 100 if end < start else end


def _find_header(lines: list[str]) -> tuple[int, list[int]] | None:
    """The header is the leading run of season labels on a line, 3 or more."""
    for i, line in enumerate(lines):
        years: list[int] = []
        for token in line.split():
            year = season_end_year(token)
            if year is None:
                break
            years.append(year)
        if len(years) >= 3 and len(set(years)) == len(years):
            return i, years
    return None


def extract_report(path: Path, report: str) -> tuple[pd.DataFrame, list[str]]:
    """One annual report's statistics table, long format."""
    notes: list[str] = []
    with pdfplumber.open(path) as pdf:
        page = None
        for i, pg in enumerate(pdf.pages):
            text = pg.extract_text() or ""
            if all(marker in text for marker in PAGE_MARKERS):
                page = (i + 1, [ln.strip() for ln in text.split("\n")])
                break

    if page is None:
        return pd.DataFrame(), [f"zespri {report}: no industry statistics page"]

    page_no, lines = page
    header = _find_header(lines)
    if header is None:
        return pd.DataFrame(), [f"zespri {report}: statistics page found but no season header"]
    hdr_i, seasons = header

    records = []
    for field, (pattern, unit) in ROWS.items():
        matched = [
            (m, ln) for ln in lines[hdr_i:] if (m := pattern.match(ln)) is not None
        ]
        if not matched:
            notes.append(f"zespri {report}: row '{field}' not present")
            continue

        match, line = matched[0]
        cells = NUMBER.findall(line[match.end():])
        values = [float(c.replace("$", "").replace(",", "")) for c in cells]

        # Some rows are truncated at the right edge of the page, losing the
        # oldest season. Seasons run most-recent-first, so left-alignment is
        # correct, but the shortfall is flagged rather than passed off as whole.
        partial = len(values) < len(seasons)
        if partial:
            notes.append(
                f"zespri {report}: row '{field}' has {len(values)} cells for "
                f"{len(seasons)} seasons; oldest {len(seasons) - len(values)} omitted"
            )
        n = min(len(values), len(seasons))
        if n == 0:
            continue

        for season, value in zip(seasons[:n], values[:n]):
            records.append(
                {
                    "report": report,
                    "season_end_year": season,
                    "field": field,
                    "value": value,
                    "unit": unit,
                    "partial_row": partial,
                    "page": page_no,
                }
            )

    return pd.DataFrame(records), notes


def extract_all(docs_dir: Path = DOCS) -> tuple[pd.DataFrame, list[str]]:
    frames, notes = [], []
    for path in sorted(docs_dir.glob("zespri_annual_*.pdf")):
        report = re.search(r"(\d{4})\.pdf", path.name).group(1)
        frame, report_notes = extract_report(path, report)
        notes.extend(report_notes)
        if not frame.empty:
            frames.append(frame)
    if not frames:
        raise RuntimeError(f"No Zespri statistics tables extracted from {docs_dir}")
    return pd.concat(frames, ignore_index=True), notes


if __name__ == "__main__":
    data, notes = extract_all()
    out = ROOT / "data" / "interim"
    out.mkdir(parents=True, exist_ok=True)
    data.to_parquet(out / "zespri_industry_long.parquet")

    print(f"{len(data):,} values from {data.report.nunique()} reports, seasons "
          f"{data.season_end_year.min()}-{data.season_end_year.max()}")
    wide = data.pivot_table(
        index="season_end_year", columns="field", values="value", aggfunc="first"
    )
    print("\n" + wide.to_string(float_format=lambda v: f"{v:,.0f}"))
    if notes:
        print("\nnotes:")
        for n in notes:
            print("  -", n)
    print(f"\nwritten -> {out / 'zespri_industry_long.parquet'}")
