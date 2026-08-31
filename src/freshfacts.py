"""Extract the kiwifruit sector table from Fresh Facts PDF editions.

Two things make this harder than it looks, and both silently corrupt the result
if ignored.

**Column headers must be parsed, never assumed positionally.** Each edition shows
five seasons: three fixed historical benchmarks followed by the two most recent.
Both the benchmark set and the label format change across editions, the 2015 to
2017 editions write `2000 2005 2010 2014 2015`, the 2018 edition onward writes
`2004/05 2009/10 2014/15 2016/17 2017/18`. Aligning by position across editions
mis-assigns seasons without raising anything.

**The layout changes in 2023.** Editions to 2020 publish `Trays submitted`,
`Trays sold`, `Yield (trays/ha)` and `Area planted# (ha)`. From 2023 the yield and
submitted rows are dropped, `Area planted` is renamed `Hectares`, and the volume
row label wraps across lines. See docs/DECISIONS.md, 2026-08-27, for the defect
this uncovered in the 2023 and 2024 editions.

Nothing here repairs data. Rows that cannot be parsed are reported and omitted
with a reason, never guessed at.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "raw" / "documents"

# A season is labelled by the calendar year it ends in. Fresh Facts states the
# boundary explicitly: "Season (ends 31 March)". So the 2015 edition's "2015" and
# the 2018 edition's "2014/15" are the same season, ending 31 March 2015.
SEASON_SPLIT = re.compile(r"^(\d{4})/(\d{2})$")
SEASON_PLAIN = re.compile(r"^(\d{4})$")

# Numeric cell: optional $, thousands separators, optional decimals.
NUMBER = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")

# How many season columns the table carries.
N_COLS = 5


@dataclass(frozen=True)
class RowSpec:
    """One row of the sector table: how to find it, and what it means."""

    field: str
    pattern: re.Pattern[str]
    unit: str


# Editions 2015-2020.
LAYOUT_A: tuple[RowSpec, ...] = (
    RowSpec("trays_submitted_m", re.compile(r"^Trays submitted", re.I), "million trays"),
    RowSpec("trays_sold_m", re.compile(r"^Trays sold", re.I), "million trays"),
    RowSpec("yield_trays_per_ha", re.compile(r"^Yield \(trays", re.I), "trays/ha"),
    RowSpec("producing_ha", re.compile(r"^Area planted", re.I), "hectares"),
    RowSpec("growers", re.compile(r"^Growers/suppliers", re.I), "count"),
    RowSpec("packhouses", re.compile(r"^Packhouses", re.I), "count"),
    RowSpec("coolstores", re.compile(r"^Coolstores", re.I), "count"),
    RowSpec("ogr_per_ha", re.compile(r"^Orchard Gate Return", re.I), "NZD/ha"),
)

# Editions 2023-2025. `hectares_as_published` is deliberately NOT named
# producing_ha: in the 2023 and 2024 editions its leading columns carry yield
# values, so it is reconciled before it earns that name.
LAYOUT_B: tuple[RowSpec, ...] = (
    RowSpec("growers", re.compile(r"^Growers\b", re.I), "count"),
    RowSpec("hectares_as_published", re.compile(r"^(NZ )?Hectares\b", re.I), "hectares"),
    RowSpec("trays_sold_k", re.compile(r"^\(3\.6kg trays sold\)", re.I), "thousand trays"),
    # The label wraps differently per edition: "OGR/per ha $..." in 2023, but
    # "Average OGR/" on one line and "per ha $..." on the next in 2025.
    RowSpec("ogr_per_ha", re.compile(r"^(?:(?:Average )?OGR/\s*)?per ha\b", re.I), "NZD/ha"),
)


def season_end_year(label: str) -> int | None:
    """Normalise a column label to the calendar year the season ends in."""
    label = label.strip()
    if m := SEASON_SPLIT.match(label):
        start, suffix = int(m.group(1)), int(m.group(2))
        end = start - (start % 100) + suffix
        if end < start:  # century rollover, e.g. 2009/10
            end += 100
        return end
    if m := SEASON_PLAIN.match(label):
        year = int(m.group(1))
        return year if 1990 <= year <= 2100 else None
    return None


def _cells(line: str, n: int = N_COLS) -> list[float] | None:
    """First `n` numeric cells on a line, or None if there are fewer.

    Only the first `n` are taken because narrative text bleeds into the right of
    these rows in several editions ("... 12,692 almost 5,000 producing hectares").
    """
    found = NUMBER.findall(line)
    if len(found) < n:
        return None
    return [float(tok.replace("$", "").replace(",", "")) for tok in found[:n]]


def _find_header(lines: list[str]) -> tuple[int, list[int]] | None:
    """Locate the season header row. Returns (line index, season end years).

    A header is a line consisting of nothing but season labels, the editions to
    2020 prefix it with "Season (ends 31 March)", those from 2023 do not. Every
    token must parse, which is what stops an ordinary row of five numbers being
    mistaken for a header.
    """
    for i, line in enumerate(lines):
        tokens = re.sub(r"Season \(ends[^)]*\)", "", line).split()
        # Take only the leading run of season labels. Narrative text bleeds onto
        # the right of this line in several editions ("... 2019/20 pollination
        # success"), and a data row never starts with a bare season label because
        # every data row starts with its own name.
        years: list[int] = []
        for token in tokens:
            year = season_end_year(token)
            if year is None:
                break
            years.append(year)
        if len(years) != N_COLS:
            continue
        if years == sorted(years) and len(set(years)) == N_COLS:
            return i, years
    return None


def extract_edition(path: Path, edition: str) -> tuple[pd.DataFrame, list[str]]:
    """One edition's kiwifruit sector table, long format. Returns (frame, notes)."""
    notes: list[str] = []
    with pdfplumber.open(path) as pdf:
        pages = [(i, p.extract_text() or "") for i, p in enumerate(pdf.pages[:14])]

    target = None
    for page_no, text in pages:
        if not re.search(r"kiwifruit", text, re.I):
            continue
        lines = [ln.strip() for ln in text.split("\n")]
        header = _find_header(lines)
        if header and any(
            spec.pattern.match(ln) for ln in lines for spec in LAYOUT_A + LAYOUT_B
        ):
            target = (page_no + 1, lines, header)
            break

    if target is None:
        return pd.DataFrame(), [f"{edition}: no kiwifruit sector table found"]

    page_no, lines, (hdr_i, seasons) = target
    layout = "A" if any(s.pattern.match(ln) for ln in lines for s in LAYOUT_A[:3]) else "B"
    specs = LAYOUT_A if layout == "A" else LAYOUT_B

    records = []
    for spec in specs:
        matched = [
            (m, ln) for ln in lines[hdr_i:] if (m := spec.pattern.match(ln)) is not None
        ]
        if not matched:
            notes.append(f"{edition}: row '{spec.field}' not present")
            continue
        # Strip the label before reading cells. The volume row's own label
        # contains a number, "(3.6kg trays sold)", which would otherwise be
        # read as the first cell and shift every season by one column.
        match, line = matched[0]
        values = _cells(line[match.end():])
        if values is None:
            notes.append(f"{edition}: row '{spec.field}' had fewer than {N_COLS} cells")
            continue
        for season, value in zip(seasons, values):
            records.append(
                {
                    "edition": edition,
                    "season_end_year": season,
                    "field": spec.field,
                    "value": value,
                    "unit": spec.unit,
                    "layout": layout,
                    "page": page_no,
                }
            )

    return pd.DataFrame(records), notes


def extract_all(docs_dir: Path = DOCS) -> tuple[pd.DataFrame, list[str]]:
    """Every downloaded edition, stacked long. Notes carry every parse failure."""
    frames, notes = [], []
    for path in sorted(docs_dir.glob("freshfacts_*.pdf")):
        edition = re.search(r"(\d{4})", path.name).group(1)
        frame, edition_notes = extract_edition(path, edition)
        notes.extend(edition_notes)
        if not frame.empty:
            frames.append(frame)
    if not frames:
        raise RuntimeError(f"No kiwifruit tables extracted from {docs_dir}")
    return pd.concat(frames, ignore_index=True), notes


if __name__ == "__main__":
    data, notes = extract_all()
    out = ROOT / "data" / "interim"
    out.mkdir(parents=True, exist_ok=True)
    data.to_parquet(out / "freshfacts_kiwifruit_long.parquet")

    print(f"{len(data):,} values from {data.edition.nunique()} editions, "
          f"{data.season_end_year.nunique()} distinct seasons "
          f"({data.season_end_year.min()}-{data.season_end_year.max()})")
    print("\nvalues per edition:")
    print(data.groupby(["edition", "layout"]).size().to_string())
    if notes:
        print("\nparse notes (nothing was guessed at):")
        for n in notes:
            print("  -", n)
    print(f"\nwritten -> {out / 'freshfacts_kiwifruit_long.parquet'}")
