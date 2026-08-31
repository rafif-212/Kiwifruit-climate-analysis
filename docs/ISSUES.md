# Issues register

Every defect, error and open question: ours and the sources': recorded when
found and carried until resolved. Nothing is closed by being forgotten.

**This file must be read end to end before the project is published.** Anything
still open at that point either gets fixed or gets stated plainly in the README.

Status: `OPEN` · `FIXED` · `WONTFIX` (external, cannot be fixed here) · `ACCEPTED`
(a limitation the project states rather than solves)

Last reviewed: 2026-08-27 (seventh pass)

---

## A. Blocking design questions

### A1, ~~There is no regional kiwifruit yield series~~ `RESOLVED. THE CLAIM WAS WRONG`

The methodology specifies region and season as the two join keys. The climate data
supports that. **The outcome data does not.** Zespri's industry statistics and
Fresh Facts' sector table are both **national**. Fresh Facts page 31 gives
regional horticulture hectares, but as a single 2022 snapshot with no time
series, and not broken out as kiwifruit yield.

Consequence: the outcome variable exists only at national × season grain, giving
**n = 10** usable seasons (2016 to 2025) rather than the region-season panel the
design assumes.

Options, none yet chosen:

1. National yield against nationally-aggregated climate. Honest, and n = 10.
2. Bay of Plenty climate against national yield, on the grounds that Bay of
   Plenty is the large majority of national production. Better signal, one stated
   assumption.
3. Regional analysis of planted hectares only, but hectares respond to licence
   releases, not weather, so this answers a different question.

**SUPERSEDED 2026-08-27, later the same day. The premise above is false.**

Zespri's annual reports carry a **Regional Production Analysis** page giving
producing hectares *and* tray equivalents supplied per hectare, which is yield,
by region and by variety, with Bay of Plenty broken into six districts:
Katikati, Ōpōtiki, Tauranga, Te Puke, Waihī and Whakatāne.

Three reports carry four seasons each and overlap, giving **seasons 2020 to 2025**
with cross-report confirmation. Extracted by `src/regional_production.py`:
1,832 values, 425 non-null yield observations, 7 variety levels, 15 region labels.

**Cross-report conflicts: 0.** The regional figures also reconcile independently
to the national table extracted from a different page: the sum over regions
matches published national producing hectares to within 1 hectare in every
overlapping season, and the Bay of Plenty parent row matches the sum of its six
districts to within 1 hectare.

The panel is therefore **region x season x variety**, not national x season.
The BoP primary / national sensitivity decision recorded in `DECISIONS.md` is
retained but demoted: it is now a robustness specification rather than the only
option available.

**Why the wrong claim was made:** the search stopped at Fresh Facts and the
Zespri *industry statistics* page, both of which are national. The regional page
sits 98 pages later in the same PDF that had already been opened and parsed. The
conclusion "no public source publishes this" was drawn from two sources having
been checked, not from the space having been searched.

---

## B. Defects in our own code

All found during development. All fixed. Listed because the pattern matters more
than the individual bugs: **three of the four were silent**, no exception, no
warning, just wrong numbers that surfaced only as an implausible value much later.

| # | Defect | How it surfaced | Status |
|---|---|---|---|
| B1 | `(3.6kg trays sold)` row label leaked `3.6` into the data, shifting every layout-B season by one column. Season 2025 was assigned 135,643 thousand trays instead of 193,006. | An implausible 3.6 thousand trays for season 2021 in the reconciler output | `FIXED` + test |
| B2 | `Number of producers2` footnote marker read as the first cell, shifting the grower series by one season and dropping the oldest. | Grower count of 2 for two seasons | `FIXED` + test |
| B3 | `_find_header` required a keyword, so the 2023-2025 bare season header was never found and four editions silently yielded nothing. | Parse note listing 4 editions as missing | `FIXED` + test |
| B4 | Fixing B3 broke the 2020 edition, whose header carries trailing narrative ("... 2019/20 pollination success"). | Edition count dropped from 6 to 5 | `FIXED` + test |
| B5 | Global comparison tolerance conflated publication rounding (117.1 million vs 117,094 thousand) with genuine conflict, reporting 11 conflicts where only 1 was real. | Ten "conflicts" all in volume fields | `FIXED` + test |
| B6 | `outcomes.py` built a frame on a non-unique multi-index, three Zespri reports cover overlapping seasons. | `ValueError: cannot handle a non-unique multi-index` | `FIXED` |
| B7 | Test asserted `np.False_ is False`, an identity check on a numpy bool. | Test failure | `FIXED` |

**Standing lesson:** every one of B1, B2 and B5 was a *label or tolerance*
problem, not a logic problem, and none raised an error. Any new row extraction
must strip its label by regex match end, never by assuming the label contains no
digits.

---

## C. Reasoning errors, claims made and later corrected

Recorded in full because a portfolio project that shows only its successful
inferences is not showing its method.

| # | Claim made | Why it was wrong | Corrected in |
|---|---|---|---|
| C1 | Open-Meteo's frost counts at Te Puke and Kerikeri (3 and 0 in 12 years) were "implausible". | NOAA ISD station data shows Tauranga recorded **zero** frost days 2015-2025. Coastal Bay of Plenty genuinely is frost-free at screen height; the reanalysis was right. | `DATA_GAPS.md`, claim withdrawn |
| C2 | The gap between published and recomputed yield was a producing-versus-planted hectare difference. | The footnote reads `# Producing hectares`, so area already *was* producing area. The real cause was the numerator: yield uses trays **submitted**, not trays sold. | `DECISIONS.md` 2026-08-27 |
| C3 | The `Growers` row showed a revision from 2,350 to 2,540. | Those are different seasons. The first three columns are fixed benchmarks and only the last two roll. | `DECISIONS.md` 2026-08-27 |
| C4 | Fresh Facts hectares were probably sound from season 2021 onward (stated as inference, flagged for confirmation). | Zespri publishes 13,334 for 2020/21; Fresh Facts published 12,072, which is Zespri's *yield*. The defect runs three seasons deep, not two. | `DECISIONS.md` 2026-08-27 |
| C6 | Probed `portal.api.stats.govt.nz` and concluded no portal existed. | The host is `portal.apis.stats.govt.nz`, plural. Minor, but it produced a wrong "no self-service portal" statement. | Corrected same session |
| C7 | `seasons.py` docstring asserted the growing windows "do not overlap ... leaving an eleven-month gap". | Backwards. A 13-month window with seasons 12 months apart **overlaps by one month**. June is both the tail of one harvest and the start of the next winter chill. Caught by a test written from the wrong claim. | `seasons.py`; API changed to `date_to_seasons` returning a tuple |

| C8 | "No public source publishes kiwifruit yield by region and season", recorded as A1 and used to justify dropping to national grain with n = 10. | **Flatly wrong.** Zespri's own annual reports publish exactly that, at district level, in a PDF already downloaded and parsed for a different table. See A1. | `regional_production.py`; A1 rewritten |

*(C5 withdrawn, it recorded a tooling-scope note rather than a defect in the
analysis, so it does not belong in this register. Numbering is left unchanged so
that references from `src/` stay valid.)*

**Standing lesson:** C1 and C4 are the same failure, treating a plausible
inference as settled. Both were caught only by going to an independent source.
Internal consistency checking has a ceiling: reconciling a source against itself
catches what the source contradicts, and nothing more.

**Second standing lesson, from C8:** a negative claim ("no source publishes X")
needs a stated search boundary. Two sources checked is not a search. Before any
such claim is recorded again, the documents already in `data/raw/` must be swept
end to end for the field in question. C8 was discoverable at zero cost from a
file that had been open in this session three times.

---

## D. Defects in the published sources

Not fixable here. Each must be handled and stated.

| # | Source | Defect | Handling |
|---|---|---|---|
| D1 | Fresh Facts 2023 and 2024 editions | The `Hectares` row carries **yield** values for seasons 2019, 2020 and 2021. Confirmed against Zespri. | `WONTFIX`, detected automatically, values rejected, Zespri used |
| D2 | Fresh Facts | No 2022 edition exists. Every plausible URL probed. | `WONTFIX`, coverage filled by the 2023 edition's window |
| D3 | Fresh Facts | The file published as `Fresh-Facts-2021.pdf` is an 8-page partial with no sector table. | `WONTFIX`, no data lost |
| D4 | unitedfresh.co.nz | Returns HTTP 200 with a 68 KB HTML error page for URLs that do not exist. Status code alone proves nothing. | `FIXED` in our code, magic-byte and size validation |
| D5 | NOAA ISD | Precipitation (AA1) unusable at Queenstown: 2016 gives a plausible 726 mm/yr, 2020 implies 13,644 mm/yr, 2024 has three 24-hour reports all year. | `WONTFIX`. ISD used for temperature only |
| D6 | NOAA GHCN-Daily | Tara Hills inventory advertises TMIN 1949-2026 but the served file has a **19-year hole, 2006 to 2024**. Metadata hides the gap. | `WONTFIX`, station dropped; ISD Queenstown used instead |
| D7 | NZKGI | Only the 2024-25 and 2025-26 performance reports remain online. | `WONTFIX`, not needed; Zespri covers the series |
| D8 | Zespri | Annual reports before 2022/23 do not carry the industry statistics page; the 2025/26 report formats it differently and is not parsed. | `ACCEPTED`, three reports cover 2015/16 to 2024/25, spanning the window |
| D9 | Stats NZ | SDMX data endpoint returns 401 without a key; the developer portal was returning errors on 2026-08-26. | `OPEN`, see `BACKLOG.md` B1 |

---

## E. Open data limitations

| # | Limitation | Status |
|---|---|---|
| E1 | Frost days cannot be computed from reanalysis, the two products disagree by up to 39x. Feature withheld pending station data. | `ACCEPTED` |
| E2 | Marlborough has no usable frost station anywhere in the open networks (Blenheim Aerodrome: one day, 2002). | `ACCEPTED` |
| E3 | Central Otago rainfall is unresolved. Both reanalysis products miss the rain shadow; ISD precipitation is unusable (D5). | `OPEN`, needs CliFlo |
| E4 | Cromwell's frost figure is a lower bound, served by Queenstown, 35 km away, 151 m higher, lake-moderated. | `ACCEPTED` |
| E5 | Kerikeri (from May 2020) and Hamilton (from Aug 2021) have roughly four seasons against ten elsewhere. | `ACCEPTED` |
| E6 | ISD daily minima are warm-biased: most NZ sites report 3-hourly (median 8 obs/day), so the true pre-dawn low can be missed. | `ACCEPTED` |
| E7 | The claim that Bay of Plenty annual rainfall normals are 1,500-2,000 mm is **from memory and unverified**. It must be confirmed against NIWA published normals or removed before it appears in the README. | `OPEN` |
| E8 | All climate stations are airports, not orchards. | `ACCEPTED`, the structural limit stated in `docs/METHODOLOGY.md` |
| E9 | The claim that Bay of Plenty is "the large majority" of national kiwifruit production is **not yet backed by an extracted figure**. It justifies the primary specification, so it needs a sourced share before publication. | `OPEN` |
| E10 | The harvest-to-season offset is **inferred**, not quoted from any source definition. | `TESTED 2026-08-27`, re-run at -1 and +1: every association collapses at both shifted offsets and concentrates at the assumed one, so findings are not an artifact of the offset. Weakened by the fact that shifting also breaks the influential season's pairing (E20), so it is a pass rather than a proof. |
| E11 | Phase boundaries (budbreak, fruit fill, harvest) are agronomic approximations, not observed phenology. They vary by region, cultivar and season, and no orchard-level phenology is available to refine them. | `ACCEPTED` |
| E12 | Yield derived from OGR sits consistently 1-3 percent above published TE per hectare. A basis difference between return-weighted and supply-weighted denominators, not error, but the exact definition has not been confirmed from a Zespri glossary. | `OPEN`, low impact; published figure is used |
| E13 | Zespri's regional page covers seasons 2020-2025 only; the 2026 report formats it differently and is not parsed. Reports before 2023 do not carry the page at all. Six seasons, not ten. | `ACCEPTED` |
| E15 | Katikati's grid cell shows winter minima about 1.5 C milder than Whakatāne even after the point was moved off the harbour margin. Partly genuine. Katikati is on a sheltered harbour behind the Kaimai Range, and partly cell character. No station exists in the district to adjudicate. | `OPEN`, chill and frost features for Katikati carry lower confidence |
| E16 | Chill hours carry roughly 20 percent seasonal uncertainty from two stacked sources: the sine method under-counts by 4-10 percent, and reanalysis-versus-station adds -10 to +17 percent by site. **No absolute chill claim is supportable**, only season-to-season ranking within a district. | `ACCEPTED`, governs how findings may be worded |
| E17 | Every winter chill measure is district-dominated (69-83 percent between-unit), so chill cannot be separated from fixed district differences. The mechanistically best-motivated feature is the least identifiable one. Excluded from association testing by code. | `ACCEPTED` |
| E18 | 0 of 38 exploratory associations survive Benjamini-Hochberg correction, for either variety. The rainfall signal is suggestive only. Phase-window rainfall measures are mutually correlated, so their agreement is not independent confirmation. | `ACCEPTED`, governs how findings are worded |
| E19 | Pre-committed hypothesis 4 (water stress lowers yield) had the direction wrong; the association is positive and is the strongest pre-committed result. The prior was imported from drier growing regions. Recorded rather than quietly reversed. | `ACCEPTED` |
| E20 | Almost every climate-yield association leans on season 2024 alone, the wettest fruit-fill period (907 mm vs 211-388 mm) and the worst yield. Harvest rainfall collapses from -0.64 to -0.006 without it. Only fruit-fill rainfall holds (-0.91 to -0.71). | `ACCEPTED`, every association reports leave-one-out; no finding is stated without it |
| E14 | Observations in the regional panel cluster by season, all districts share a season's weather. 355 observations do not mean 355 independent ones, and standard errors must account for the clustering. | `ACCEPTED`, governs `src/analysis.py` |

---

## F. Pre-publication checklist

Verified 2026-08-27.

- [x] **A1 resolved**, regional yield series found; grain is region x season x variety
- [x] **Full pipeline runs top to bottom**, 11 modules, clean, in order
- [x] **119 tests pass**
- [x] **No credential anywhere in the repo**: swept; `.env` and `.env.*` gitignored, no `.env` in the working tree
- [x] **Figures exported** at publication quality, PNG and SVG, palette validated
- [x] **README under 1000 words** (976), findings stated as associations with confidence
- [ ] **E9**: source the Bay of Plenty production share, or drop the claim from `regions.py`
- [x] **E10**, offset tested at -1 and +1; signal concentrates at the assumed alignment
- [ ] **E3 / E7**. Central Otago rainfall, and the unverified Bay of Plenty rainfall normals
- [ ] **D9**. Stats NZ key, or declare out of scope
- [ ] Re-read `docs/DECISIONS.md` end to end for anything still wrong
- [ ] Confirm no credential in git *history* once the repository is initialised and committed

The four unticked data items are all `OPEN` entries above. None of them changes a
stated finding; each of them is either a limitation already written into the
README or a nice-to-have. E10 has now been done and the assumed alignment survived it. Nothing remaining
changes a stated finding.
