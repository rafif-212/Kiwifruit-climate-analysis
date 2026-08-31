"""Variety-level orchard gate returns, and the yield they imply.

## What this module is for, after being demoted

This was written as the yield source when issue A1 held that no regional yield
series existed. A1 was wrong (see `docs/ISSUES.md` C8), and
`src/regional_production.py` now supplies yield directly as published tray
equivalents per hectare, across more seasons and with a region dimension.

**This module is no longer the yield source.** It keeps two jobs that the
regional page cannot do:

1. **Orchard gate return**, the *economic* outcome, in dollars per hectare and
   per tray. The regional page reports volume only. A season can be good for
   yield and bad for returns, and separating those is worth doing.
2. **An independent check on the published yield.** Comparing yield derived here
   as OGR-per-hectare over OGR-per-tray against the regionally published TE per
   hectare, over 20 variety-seasons: 17 agree within 7 percent, mean absolute gap
   3.3 percent, and the derived figure sits consistently 1 to 3 percent high:
   a basis difference, not noise. The single outlier is RubyRed 2024 at -28
   percent, which is precisely the variety-season where the two publishers
   disagree on per-tray return (18.87 against 26.34, carrying a footnote marker).
   Two methods agreeing to 3 percent across five varieties, and diverging exactly
   where a known source conflict sits, is a stronger statement about both than
   either could make alone.

The within-season variety contrast that motivated this module still holds, Green
swings roughly twice as hard as SunGold season to season, but it is now better
tested on the regional panel, where it can be seen district by district.

## Deriving yield from returns

Neither publisher gives trays per hectare by variety. Both give orchard gate
return per tray **and** per hectare for the same variety and season, and

    trays per hectare = (return per hectare) / (return per tray)

is exact arithmetic on two published figures, not an estimate. Its one weakness
is that both figures are rounded to the cent and the dollar, so the quotient
carries their rounding; `yield_precision` records how coarse that makes it.

## Two layouts, and a trap in one of them

**Fresh Facts** prints four values: two per-tray seasons then two per-hectare
seasons, with the seasons ascending.

**Zespri annual reports** print six, because they interleave a forecast:

    2024/25 Final | 2024/25 February Forecast | 2023/24 Final   (per tray)
    2024/25 Final | 2024/25 February Forecast | 2023/24 Final   (per hectare)

Taking the February Forecast columns would silently substitute a forecast for an
actual. Only the Final columns are read, and `ZESPRI_COLUMNS` states which those
are rather than leaving it to positional luck.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd
import pdfplumber

# pdfminer emits colour-space warnings on these PDFs that say nothing about the data.
logging.getLogger("pdfminer").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "raw" / "documents"

MONEY = re.compile(r"\$[\d,]+(?:\.\d+)?")
# Matches 19xx/xx as well as 20xx/xx, to agree with src/seasons.py. Still narrow
# enough not to catch arbitrary slash-separated numbers in body text.
SEASON = re.compile(r"((?:19|20)\d{2})/(\d{2})")

# Published variety labels to canonical names. "Green14" is the cultivar code
# Zespri uses for the variety Fresh Facts prints as "Sweet Green"; they are the
# same pool and must not become two.
VARIETY_NAMES: dict[str, str] = {
    "zespri green": "Green",
    "zespri organic green": "Organic Green",
    "zespri sungold kiwifruit": "SunGold",
    "zespri sungold": "SunGold",
    "zespri organic sungold kiwifruit": "Organic SunGold",
    "zespri organic sungold": "Organic SunGold",
    "zespri green14": "Sweet Green",
    "zespri sweet green": "Sweet Green",
    "zespri rubyred kiwifruit": "RubyRed",
    "zespri rubyred": "RubyRed",
}

VARIETY_LINE = re.compile(
    r"^(Zespri (?:Organic )?(?:Green14|Green|SunGold|RubyRed|Sweet Green)"
    r"(?: Kiwifruit)?)\s+(.*)$"
)

# Which of the six Zespri columns are Final rather than February Forecast.
# (column index, season offset from the report's current season, metric)
ZESPRI_COLUMNS: tuple[tuple[int, int, str], ...] = (
    (0, 0, "ogr_per_tray"),
    (2, -1, "ogr_per_tray"),
    (3, 0, "ogr_per_ha"),
    (5, -1, "ogr_per_ha"),
)

# Fresh Facts prints four columns, seasons ascending, per-tray then per-hectare.
FRESHFACTS_COLUMNS: tuple[tuple[int, int, str], ...] = (
    (0, -1, "ogr_per_tray"),
    (1, 0, "ogr_per_tray"),
    (2, -1, "ogr_per_ha"),
    (3, 0, "ogr_per_ha"),
)


def season_end_year(label: str) -> int:
    """"2024/25" -> 2025."""
    match = SEASON.search(label)
    if match is None:
        raise ValueError(f"not a season label: {label!r}")
    start, suffix = int(match.group(1)), int(match.group(2))
    end = start - (start % 100) + suffix
    return end + 100 if end < start else end


def _money(values: list[str]) -> list[float]:
    return [float(v.replace("$", "").replace(",", "")) for v in values]


def _canonical_variety(label: str) -> str | None:
    return VARIETY_NAMES.get(" ".join(label.lower().split()))


def _extract_page(
    lines: list[str], spec: tuple[tuple[int, int, str], ...], n_expected: int,
    current_season: int, source: str, page: int,
) -> list[dict]:
    records = []
    for line in lines:
        match = VARIETY_LINE.match(line.strip())
        if match is None:
            continue
        variety = _canonical_variety(match.group(1))
        if variety is None:
            continue
        values = _money(MONEY.findall(match.group(2)))
        if len(values) < n_expected:
            continue
        for index, offset, metric in spec:
            records.append(
                {
                    "source": source,
                    "page": page,
                    "variety": variety,
                    "season_end_year": current_season + offset,
                    "metric": metric,
                    "value": values[index],
                }
            )
    return records


def extract_zespri(path: Path, report: str) -> list[dict]:
    """Variety returns from a Zespri annual report. Final columns only."""
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages[:80]):
            text = page.extract_text() or ""
            if "Average Orchard Gate Returns" not in text:
                continue
            if "February" not in text:  # the six-column forecast layout
                continue
            lines = text.split("\n")
            seasons = sorted({season_end_year(m.group(0)) for m in SEASON.finditer(text)})
            if not seasons:
                continue
            return _extract_page(
                lines, ZESPRI_COLUMNS, 6, max(seasons), f"zespri_{report}", i + 1
            )
    return []


def extract_freshfacts(path: Path, edition: str) -> list[dict]:
    """Variety returns from a Fresh Facts edition. Four columns, seasons ascending."""
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if "Per Hectare" not in text or "Fruit Category" not in text:
                continue
            header = next(
                (ln for ln in text.split("\n")
                 if "Fruit Category" in ln and len(SEASON.findall(ln)) >= 2),
                None,
            )
            if header is None:
                continue
            seasons = sorted({season_end_year(m.group(0)) for m in SEASON.finditer(header)})
            records = _extract_page(
                text.split("\n"), FRESHFACTS_COLUMNS, 4, max(seasons),
                f"freshfacts_{edition}", i + 1,
            )
            if records:
                return records
    return []


def extract_all(docs_dir: Path = DOCS) -> pd.DataFrame:
    records: list[dict] = []
    for path in sorted(docs_dir.glob("zespri_annual_*.pdf")):
        records += extract_zespri(path, re.search(r"(\d{4})\.pdf", path.name).group(1))
    for path in sorted(docs_dir.glob("freshfacts_*.pdf")):
        records += extract_freshfacts(path, re.search(r"(\d{4})\.pdf", path.name).group(1))
    if not records:
        raise RuntimeError(f"No variety returns extracted from {docs_dir}")
    return pd.DataFrame(records)


# Varieties whose yield is driven by vine age rather than by weather. Zespri's
# own note on RubyRed: 280 hectares producing for two years or less averaged
# 3,674 trays/ha against 6,349 for vines older than two years. A cultivar still
# filling out its canopy cannot be read as a climate signal.
IMMATURE_VARIETIES: frozenset[str] = frozenset({"RubyRed"})

# Source preference when publishers disagree, most trusted first. Zespri is the
# primary record and Fresh Facts republishes it, the same rule as src/outcomes.py.
def _source_rank(source: str) -> tuple[int, str]:
    return (0 if source.startswith("zespri") else 1, source)


def derive_yield(long: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """trays/ha = OGR per hectare / OGR per tray, per variety per season.

    Where publishers disagree, **Zespri wins**; it is the primary record and
    Fresh Facts republishes it. The median was used at first and happened to give
    the same answer, but only because Zespri appeared twice; that is luck, not a
    rule, and it would have silently picked the wrong value had one Zespri report
    been missing.
    """
    ranked = long.assign(_rank=long.source.map(_source_rank)).sort_values("_rank")
    preferred = ranked.drop_duplicates(["variety", "season_end_year", "metric"], keep="first")

    wide = preferred.pivot_table(
        index=["variety", "season_end_year"],
        columns="metric",
        values="value",
        aggfunc="first",
    ).reset_index()
    spread = (
        long.groupby(["variety", "season_end_year", "metric"])
        .value.agg(["min", "max", "count"])
        .reset_index()
    )
    spread["disagrees"] = spread["max"] - spread["min"] > 1e-9
    chosen = preferred.set_index(["variety", "season_end_year", "metric"])
    spread["chosen"] = [
        chosen.value.get((r.variety, r.season_end_year, r.metric))
        for r in spread.itertuples()
    ]
    spread["chosen_source"] = [
        chosen.source.get((r.variety, r.season_end_year, r.metric))
        for r in spread.itertuples()
    ]

    wide = wide.dropna(subset=["ogr_per_ha", "ogr_per_tray"])
    wide["yield_trays_per_ha"] = (wide.ogr_per_ha / wide.ogr_per_tray).round(0)
    # Both inputs are rounded before publication, so the quotient inherits their
    # granularity. This is the half-width of the implied interval, in trays/ha.
    wide["yield_precision"] = (
        (0.005 / wide.ogr_per_tray + 0.5 / wide.ogr_per_ha) * wide.yield_trays_per_ha
    ).round(1)
    # Carried on every row so a downstream filter is a column test, not tribal
    # knowledge about which cultivars were still filling out their canopy.
    wide["climate_interpretable"] = ~wide.variety.isin(IMMATURE_VARIETIES)
    return wide, spread


if __name__ == "__main__":
    long = extract_all()
    wide, spread = derive_yield(long)

    interim = ROOT / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    long.to_parquet(interim / "variety_returns_long.parquet")
    wide.to_parquet(interim / "variety_yield.parquet")

    print(f"{len(long):,} values from {long.source.nunique()} documents, "
          f"seasons {long.season_end_year.min()}-{long.season_end_year.max()}, "
          f"{long.variety.nunique()} varieties\n")
    print(wide.pivot_table(index="season_end_year", columns="variety",
                           values="yield_trays_per_ha")
          .to_string(float_format=lambda v: f"{v:,.0f}"))

    conflicts = spread[spread.disagrees]
    print(f"\ncross-source conflicts: {len(conflicts)} (Zespri preferred)")
    if not conflicts.empty:
        print(conflicts[["variety", "season_end_year", "metric", "min", "max",
                         "count", "chosen", "chosen_source"]].to_string(index=False))

    excluded = sorted(set(wide.loc[~wide.climate_interpretable, "variety"]))
    print(f"\nexcluded from climate analysis (vine age dominates): {excluded}")

    mature = wide[wide.climate_interpretable]
    print(f"usable: {mature.variety.nunique()} varieties x "
          f"{mature.season_end_year.nunique()} seasons = {len(mature)} rows")
    print(f"\nwritten -> {interim / 'variety_yield.parquet'}")
