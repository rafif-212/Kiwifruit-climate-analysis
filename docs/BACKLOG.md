# Backlog

Work that is known, scoped and not yet done. Blocked items name what unblocks
them. Nothing here is forgotten; if an item is dropped it gets struck through
with a reason rather than deleted.

Last reviewed: 2026-08-27 (second pass)

## Blocked on an external dependency

| # | Item | Blocked by | Impact if never unblocked |
|---|---|---|---|
| B1 | Stats NZ `AGR_AGR_002` (Horticulture by Regional Council) | Free API key from portal.apis.stats.govt.nz. Portal was returning errors on 2026-08-26; retry. | Lose cross-crop planted area by regional council. Kiwifruit outcomes unaffected, Fresh Facts covers those. |
| B2 | NIWA CliFlo station data | Subscriber account approval | Marlborough keeps no frost series at all; Central Otago rainfall stays unresolved. Both already documented in DATA_GAPS.md. |

`src/statsnz.py` is written and will work the moment B1 clears, it reads
`STATS_NZ_API_KEY` from `.env` and fails loudly if absent. Nothing else needs to
change.

## Not blocked, not yet done

| # | Item | Why it matters |
|---|---|---|
| N1 | Fresh Facts extractor | The 10 downloaded PDFs are the outcome series. Needs per-edition header parsing: the 2015-2020 layout differs from 2023-2025, and positional column alignment across editions silently mis-assigns seasons (see DECISIONS.md, 2026-08-26). |
| N2 | `src/regions.py` canonical region list | Cannot be written until N1 exposes the region strings Fresh Facts actually uses. Writing it before that means guessing. |
| N3 | `src/seasons.py` growing-season window | Needs a stated, justified southern-hemisphere season boundary. Blocked on nothing; do alongside N1. |
| N4 | Winter chill accumulation feature | Kiwifruit budbreak depends on it. Data is already on disk (reanalysis back to 2014-06-01 precisely so the winter preceding the first analysed season is covered). |
| ~~N5~~ | ~~Notebooks 01-06~~ | **Superseded 2026-08-27.** The narrative lives in the module docstrings instead, where it sits beside the code it describes, is covered by tests, and cannot drift out of date. Recorded in `docs/METHODOLOGY.md`. |

## Known gaps in the sources themselves

These are not tasks. They are facts about the world that no amount of work fixes.

- No Fresh Facts 2022 edition exists. Every plausible URL was probed.
- The file published as `Fresh-Facts-2021.pdf` is an 8-page partial document with
  no kiwifruit sector table. No data is lost: the 2023 edition covers 2018/19 to
  2022/23.
- ~~Yield in trays per hectare is published only to season 2020.~~ **Resolved
  2026-08-27** by going to the primary source: Zespri's annual reports publish
  `Production per hectare (trays submitted)` for every season. The series is
  unbroken 2016 to 2025 on a single measure. See DECISIONS.md.
- Zespri annual reports before 2022/23 do not carry the industry statistics page,
  and the 2025/26 report formats it differently. Coverage from the three usable
  reports is 2015/16 to 2024/25, which spans the analysis window.
- NZKGI publishes only the 2024-25 and 2025-26 performance reports online.
- NOAA ISD has no usable Marlborough station (Blenheim Aerodrome: one day, 2002).
- ISD precipitation is unusable for Central Otago (2020 implies 13,644 mm/yr).
