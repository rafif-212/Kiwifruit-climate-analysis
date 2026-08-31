"""Regional kiwifruit production from Zespri's annual reports.

## This supersedes issue A1

A1 recorded that no public source publishes kiwifruit yield by region and season,
and concluded the analysis had to run at national grain with n = 10. **That was
wrong.** Zespri's annual reports carry a *Regional Production Analysis* page
giving, for every variety:

- **producing hectares**, and
- **tray equivalents supplied per hectare**; which is yield,

broken down by region, and within Bay of Plenty by district: Katikati, Ōpōtiki,
Tauranga, Te Puke, Waihī and Whakatāne. Three of those districts are already
climate points in this project.

Each report carries four seasons and the reports overlap, so seasons 2020 to 2026
are available with cross-report confirmation.

## Layout

    2024/25   2023/24   2022/23   2021/22          <- seasons, DESCENDING
    Producing TE supplied  Producing TE supplied   ...
    ha        per ha       ha        per ha        ...
    Zespri Green Kiwifruit                          <- variety header
    Northland          50  6,726  54  4,114  ...    <- region row, 8 values
    Bay of Plenty   4,856 11,199 ...
    - Te Puke       2,575 11,695 ...                <- district row, prefixed
    Total producing hectares  5,598  5,757 ...      <- 4 values, not 8
    Average TE supplied per hectare  10,678 ...     <- 4 values, not 8

Two things to be careful of. Seasons run **descending**, so the leftmost pair is
the most recent. And an en dash means "no production", not zero and not a
district marker: the same character introduces sub-district rows, so position
decides which it is.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd
import pdfplumber

logging.getLogger("pdfminer").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "raw" / "documents"

PAGE_MARKER = "Regional Production Analysis"
SEASON = re.compile(r"((?:19|20)\d{2})/(\d{2})")

# A cell is a number with optional thousands separators, or a dash meaning none.
# Written as escapes, not literal characters. Zespri's PDFs use an en dash both
# to introduce a sub-district row and to mean "no production", so these three
# characters are *data* this parser must match. A find-and-replace over the
# source once rewrote them as plain hyphens and the extractor silently returned
# nothing; escapes cannot be clobbered that way.
DASHES = "–—-"  # en dash, em dash, hyphen
CELL = re.compile(rf"(\d[\d,]*|[{DASHES}])")

# The trailing \d* consumes a footnote marker: the 2023 report prints
# "Zespri SunGold Kiwifruit1". Without it the header is not recognised and every
# SunGold row is silently attributed to the variety above it.
VARIETY_HEADER = re.compile(
    r"^Zespri (Organic Green|Organic SunGold|Green14|Green|SunGold|Sweet Green|RubyRed)"
    r"(?: Kiwifruit)?\d*\s*$"
)

# The table closes with an all-variety total, which is the aggregate the analysis
# actually wants. It is not prefixed "Zespri <variety>", so without its own
# pattern every one of its rows was being attributed to RubyRed: the last
# variety section above it.
ALL_VARIETIES_HEADER = re.compile(r"^All Zespri Kiwifruit\s*$")
ALL_VARIETIES = "All varieties"

# A variety header appearing mid-line means pdfplumber has interleaved a
# two-column layout, as it does for the 2024 report's page 58. Line-based parsing
# is meaningless on such a page, so it is re-read column by column instead.
INTERLEAVED = re.compile(r".+\s+Zespri (?:Organic )?(?:Green|SunGold|Sweet Green|RubyRed)")

VARIETY_NAMES = {
    "Green": "Green",
    "Organic Green": "Organic Green",
    "SunGold": "SunGold",
    "Organic SunGold": "Organic SunGold",
    "Sweet Green": "Sweet Green",
    "Green14": "Sweet Green",
    "RubyRed": "RubyRed",
}

# Rows that summarise rather than report a region.
SUMMARY_ROWS = re.compile(r"^(Total producing hectares|Average TE supplied per hectare)")

# Region labels as Zespri prints them. Districts arrive prefixed with an en dash.
REGION_ROW = re.compile(rf"^([{DASHES}]\s*)?([A-Za-zĀ-ſ'’\. ]+?)\s+((?:[\d,]+|[{DASHES}])(?:\s+(?:[\d,]+|[{DASHES}]))*)\s*$")

METRICS = ("producing_ha", "te_per_ha")


def season_end_year(label: str) -> int:
    match = SEASON.search(label)
    if match is None:
        raise ValueError(f"not a season label: {label!r}")
    start, suffix = int(match.group(1)), int(match.group(2))
    end = start - (start % 100) + suffix
    return end + 100 if end < start else end


def _cell(token: str) -> float | None:
    """A dash means no production in that region for that variety, not zero."""
    if token in DASHES or not token.strip():
        return None
    return float(token.replace(",", ""))


def _find_season_header(lines: list[str]) -> tuple[int, list[int]] | None:
    for i, line in enumerate(lines):
        matches = SEASON.findall(line)
        if len(matches) >= 3:
            years = [season_end_year(f"{a}/{b}") for a, b in matches]
            if years == sorted(years, reverse=True) and len(set(years)) == len(years):
                return i, years
    return None


def extract_report(path: Path, report: str) -> tuple[pd.DataFrame, list[str]]:
    """One report's regional production table, long format."""
    notes: list[str] = []
    def read(page) -> str:
        """Page text, re-read column by column when the layout is two-column.

        pdfplumber reads across the page, so a two-column table comes back with
        the left column's row and the right column's row spliced into one line.
        Cropping to each half restores reading order.
        """
        text = page.extract_text() or ""
        if not any(INTERLEAVED.match(ln) for ln in text.split("\n")):
            return text
        mid = page.width / 2
        halves = [
            page.crop((0, 0, mid, page.height)).extract_text() or "",
            page.crop((mid, 0, page.width, page.height)).extract_text() or "",
        ]
        return "\n".join(halves)

    with pdfplumber.open(path) as pdf:
        pages = [
            (i + 1, read(pg))
            for i, pg in enumerate(pdf.pages)
            if PAGE_MARKER in (pg.extract_text() or "")
        ]
        # The table runs over more than one page; the marker appears only on the
        # first. A following page is carried when it repeats the season header
        # AND names a variety, the season-header test alone would also match the
        # industry statistics page that follows it in some reports.
        if pages:
            first = pages[0][0]
            for offset in (1, 2):
                nxt = first + offset
                if nxt - 1 >= len(pdf.pages):
                    continue
                page = pdf.pages[nxt - 1]
                raw = page.extract_text() or ""
                if PAGE_MARKER in raw:
                    continue
                if not VARIETY_HEADER.search(raw) and not any(
                    VARIETY_HEADER.match(ln.strip()) for ln in raw.split("\n")
                ):
                    continue
                if _find_season_header(raw.split("\n")):
                    pages.append((nxt, read(page)))

    if not pages:
        return pd.DataFrame(), [f"zespri {report}: no regional production page"]

    records = []
    for page_no, text in sorted(set(pages)):
        lines = [ln.rstrip() for ln in text.split("\n")]
        header = _find_season_header(lines)
        if header is None:
            notes.append(f"zespri {report} p{page_no}: no season header")
            continue
        hdr_i, seasons = header
        n_expected = len(seasons) * len(METRICS)

        variety = None
        for line in lines[hdr_i + 1:]:
            stripped = line.strip()
            if not stripped:
                continue

            head = VARIETY_HEADER.match(stripped)
            if head:
                variety = VARIETY_NAMES[head.group(1)]
                continue
            if ALL_VARIETIES_HEADER.match(stripped):
                variety = ALL_VARIETIES
                continue
            if SUMMARY_ROWS.match(stripped) or variety is None:
                continue

            row = REGION_ROW.match(stripped)
            if row is None:
                continue
            is_district = bool(row.group(1))
            region = row.group(2).strip()
            cells = CELL.findall(row.group(3))
            if len(cells) != n_expected:
                continue

            values = [_cell(c) for c in cells]
            for s_index, season in enumerate(seasons):
                for m_index, metric in enumerate(METRICS):
                    value = values[s_index * len(METRICS) + m_index]
                    records.append(
                        {
                            "report": report,
                            "page": page_no,
                            "variety": variety,
                            "region_raw": region,
                            "is_district": is_district,
                            "season_end_year": season,
                            "metric": metric,
                            "value": value,
                        }
                    )

    if not records:
        return pd.DataFrame(), notes + [f"zespri {report}: page found but no rows parsed"]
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
        raise RuntimeError(f"No regional production extracted from {docs_dir}")
    return pd.concat(frames, ignore_index=True), notes


def reconcile(long: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Collapse overlapping reports, preferring the latest, and report conflicts."""
    keys = ["variety", "region_raw", "is_district", "season_end_year", "metric"]
    spread = (
        long.dropna(subset=["value"])
        .groupby(keys)
        .value.agg(["min", "max", "count"])
        .reset_index()
    )
    spread["disagrees"] = (spread["max"] - spread["min"]).abs() > 1e-9

    latest = long.sort_values("report").drop_duplicates(keys, keep="last")
    return latest, spread


if __name__ == "__main__":
    long, notes = extract_all()
    latest, spread = reconcile(long)

    interim = ROOT / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    latest.to_parquet(interim / "regional_production_long.parquet")

    print(f"{len(long):,} values from {long.report.nunique()} reports")
    print(f"seasons {long.season_end_year.min()}-{long.season_end_year.max()}, "
          f"{long.variety.nunique()} varieties, "
          f"{long.region_raw.nunique()} region labels "
          f"({int(long.is_district.sum() > 0) and long[long.is_district].region_raw.nunique()} districts)")

    yields = latest[(latest.metric == "te_per_ha") & latest.value.notna()]
    print(f"\nnon-null yield observations: {len(yields):,}")
    print("\nBay of Plenty districts, SunGold yield (TE/ha):")
    bop = yields[(yields.variety == "SunGold") & yields.is_district]
    print(bop.pivot_table(index="region_raw", columns="season_end_year",
                          values="value").to_string(float_format=lambda v: f"{v:,.0f}"))

    conflicts = spread[spread.disagrees]
    print(f"\ncross-report conflicts: {len(conflicts)}")
    if not conflicts.empty:
        print(conflicts.head(12).to_string(index=False))
    for n in notes:
        print("  note:", n)
    print(f"\nwritten -> {interim / 'regional_production_long.parquet'}")
