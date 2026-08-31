# Decisions log

Every cleaning, exclusion and modelling decision, in the order it was made.
An analyst who disagrees with a choice should be able to find it here, see the
reasoning, and know how many rows it affected.

Format:

## YYYY-MM-DD, short title

**Context:** what was found in the data.
**Decision:** what was done.
**Rows affected:** count, and what proportion of the relevant subset.
**Alternative considered:** what else was possible and why it was not chosen.
**Reversible:** yes or no, and where the pre-change data lives if yes.

---

<!-- entries below -->

## 2026-08-26. Climate backbone is gridded reanalysis, not station observations

**Context:** NIWA CliFlo is the authoritative source for New Zealand station
climate data, but it requires a subscriber account and the account is granted on
NIWA's timetable, not ours. Waiting blocks every downstream stage.

**Decision:** build the climate backbone from two keyless open reanalysis
products. Open-Meteo (ERA5 family) and NASA POWER (MERRA-2 family), pulled by
`src/climate_sources.py`. Both are pulled for every point, independently, and
kept as separate rows rather than averaged. CliFlo is still to be obtained, and
when it arrives it becomes the validation set, not a replacement.

**Rows affected:** none excluded. This adds a `source` column; no record is
dropped or merged away.

**Alternative considered:** wait for CliFlo and start with station data. Rejected
because it blocks the whole build on an external approval. Also considered using
a single reanalysis product, which is faster but leaves no way to show how much
the choice of product moves a result.

**Reversible:** yes. Reanalysis and station data live in separate files in
`data/raw/`, distinguished by the `source` column throughout.

**What this costs, stated plainly:** reanalysis is modelled, not measured. Over
the full 2014-06-01 to 2025-12-31 window at Te Puke (4,232 days, no missing days
in either product) the two disagree materially:

| | Open-Meteo (ERA5) | NASA POWER (MERRA-2) |
|---|---|---|
| Mean daily minimum temp | 10.76 C | 10.27 C |
| Total rainfall | 19,434 mm | 14,023 mm |
| Grid elevation at this point | 27 m | 287 m |

The rainfall gap is 39 percent, which is far too large to average away. Published
Bay of Plenty annual normals are roughly 1,500-2,000 mm, putting Open-Meteo's
implied 1,676 mm/yr in range and NASA POWER's 1,210 mm/yr low; this must be
confirmed against NIWA normals before it is stated as a finding. **Working rule:
Open-Meteo is primary for rainfall and sunshine, NASA POWER is a cross-check
only, and any rainfall-derived feature: dry-spell length above all: carries
this uncertainty into every result that uses it.**

NASA POWER placed the
point at 287 m elevation against Open-Meteo's 27 m, because MERRA-2's cell is
coarse enough to average the coastal flats together with the hills behind them.
Any frost-day count from a coarse grid is therefore suspect and must be reported
with that caveat, or dropped. Reanalysis also has no missing days by
construction, which means it cannot support the station-coverage and
missing-day analysis that CliFlo would. That gap belongs in docs/DATA_GAPS.md.

## 2026-08-26. Open-Meteo is primary; frost days withheld from the feature table

**Context:** with all 11 points pulled (98,208 daily rows), the two reanalysis
products were compared systematically by `src/source_comparison.py`. Frost-day
counts differ by up to 39x, annual rainfall by up to 41 percent, and NASA POWER's
grid elevation exceeds Open-Meteo's by 579 m at Cromwell and 391 m at Blenheim.

**Decision:** Open-Meteo is the primary source for temperature, rainfall,
sunshine and soil temperature, on the grounds that its finer grid places every
point within a plausible elevation of the actual growing flats. NASA POWER is
retained in full as an independent cross-check and as the second computation
required by rule 4. Frost days is withheld from the feature table pending NIWA
station data. Central Otago is provisionally excluded pending confirmation
against NIWA rainfall normals.

**Rows affected:** none deleted. All 98,208 rows from both sources remain in
`data/raw/`, separated by the `source` column. The withholding applies to one
derived feature, not to any record.

**Alternative considered:** averaging the two products into a single series.
Rejected outright, it would have produced a smooth, confident-looking frost
count that is a blend of 39 and 0, and hidden the exact problem most worth
reporting.

**Reversible:** yes, entirely. Both sources are on disk and the comparison is one
command.

## 2026-08-26. Frost computed from station observation only; earlier claim withdrawn

**Context:** the previous entry withheld frost days on the grounds that the two
reanalysis products disagreed by up to 39x, and asserted that Open-Meteo's near-zero
frost counts at Te Puke and Kerikeri were implausible. NOAA ISD station data was
then obtained (keyless, no registration) for 10 of the 11 points and the assertion
was tested rather than assumed.

**What the test showed:** the assertion was wrong. Tauranga observed zero frost
days from 2015 to August 2025, matching Open-Meteo exactly. Coastal Bay of Plenty
is genuinely frost-free at screen height. The actual failure is confined to places
where frost occurs, where Open-Meteo under-counts by 2x to 15x while still
correlating with observed daily minima at 0.79 to 0.86.

**Decision:** frost days is computed from ISD station observations only. It is
never taken from reanalysis, and it is absent rather than estimated for places
with no station. Reanalysis remains the source for growing degree days, rainfall,
sunshine and soil temperature, on the explicit principle that it is fit for
features integrating the middle of the distribution and unfit for features
counting threshold crossings in the tail. That principle also governs any future
hot-day or chill-hour feature defined by a cutoff.

**Rows affected:** none deleted. Adds 37,253 place-days (28,793 distinct station-days from 8 stations) across 10 places to
`data/raw/`. Marlborough gains no frost feature; Northland and Waikato series
begin 2020 and 2021 respectively.

**Alternative considered:** bias-correcting Open-Meteo frost counts against the
station record. Rejected. The discrepancy is not a stable offset, it is 2x at
Cromwell and 15x at Hamilton, so a correction factor would have to be fitted per
site, which is fitting the answer rather than measuring it, and there would be no
correction available for Marlborough where it is most needed.

**Reversible:** yes. Station and reanalysis data are separate files distinguished
by the `source` column; the validation is one command,
`python src/frost_validation.py`.

**What this does not fix:** rainfall. ISD precipitation for Queenstown is
internally inconsistent (726 mm/yr implied in 2016, 13,644 mm/yr in 2020) and is
not used. Central Otago rainfall remains an open gap requiring NIWA CliFlo.

## 2026-08-26, Fresh Facts is the outcome source; use its published yield, never a recomputed one

> **CORRECTED 2026-08-27.** The decision below stands. Its stated *reason* was
> wrong: it attributed the gap between published and recomputed yield to a
> producing-versus-planted hectare difference. The footnote in every edition
> reads `# Producing hectares`, so `Area planted` already **is** producing area.
> The real cause is the numerator, see the 2026-08-27 entry.

**Context:** all ten available Fresh Facts editions were downloaded and the
kiwifruit sector page extracted from each. The page carries a five-column table:
three fixed historical benchmark seasons followed by the two most recent seasons,
so consecutive editions overlap by one season. Three rows matter here, `Trays
sold`, `Area planted (ha)` and `Yield (trays/ha)`.

**Decision:** take the **published** `Yield (trays/ha)` row as the outcome
variable. Do not derive yield by dividing trays sold by area planted.

**Why:** the two do not agree, and the disagreement grows.

| Season col | Published yield | Trays / area planted | Ratio |
|---|---|---|---|
| 2015 ed., col 4 | 8,023 | 7,867 | 1.020 |
| 2015 ed., col 5 | 8,706 | 8,475 | 1.027 |
| 2016 ed., col 5 | 10,157 | 9,610 | 1.057 |
| 2017 ed., col 5 | 11,838 | 10,948 | 1.081 |

Fresh Facts divides by **producing** hectares; the `Area planted` row counts
every hectare in the ground including vines too young to fruit. The wedge between
them widens from 2 percent to 8 percent across three editions, which is the
SunGold planting boom showing up as non-producing area. A naive recomputation
would therefore introduce a spurious downward trend in yield precisely over the
period of fastest expansion, the same trap, in mirror image, as using raw export
tonnage as the outcome.

**Rows affected:** none dropped. This selects one published row over a derived
one.

**Alternative considered:** recomputing yield for consistency across sources.
Rejected for the reason above. The planted-minus-producing wedge is retained as
its own derived column, since it is a usable proxy for how much of each region's
area was immature in a given season.

**Reversible:** yes, both rows are extracted and kept.

## 2026-08-26. Cross-edition overlap used as the independent recomputation

**Context:** rule 4 requires headline figures to be computed a second way.
Consecutive Fresh Facts editions republish one overlapping season, which gives a
free independent check on every extracted value.

**Decision:** every overlapping season is compared across the two editions that
publish it. A mismatch is logged as a revision, not silently overwritten, and the
later edition's value is used.

**Result on first pass:** two of three overlaps agree exactly. One is a genuine
revision, the 2015 edition published a yield of **8,706 trays/ha**, and the 2016
edition restated the same season as **8,662**, a 0.5 percent downward correction.
`Area planted`, `Growers` and `Trays sold` matched exactly across the same pair,
so the revision is to the producing-hectare denominator alone.

**Note on an earlier misreading:** the `Growers` row appeared at first to show a
2,350 to 2,540 revision. It does not. The first three columns are fixed benchmark
seasons and only the last two roll, so those two figures are different seasons,
not one season revised. Column headers must be parsed per edition; positional
alignment across editions is unsafe and would silently mis-assign seasons.

**Reversible:** yes.

## 2026-08-27. Yield is trays SUBMITTED per hectare, not trays sold

**Context:** the previous entry could not explain why published `Yield (trays/ha)`
exceeded `Trays sold / Area planted` by a ratio that grew from 1.020 to 1.081.
Reading the full table rather than the extracted rows resolved it. Every edition
from 2015 to 2020 carries **two** volume rows, `Trays submitted*` and
`Trays sold`, and the footnote defines `# Producing hectares`.

**Verification**, published yield against trays submitted / area planted:

| Season | Submitted (M) | Area (ha) | Recomputed | Published |
|---|---|---|---|---|
| 2015 | 97.8 | 11,233 | 8,706 | 8,706 |
| 2016 | 123.8 | 12,185 | 10,160 | 10,157 |
| 2017 | 148.9 | 12,578 | 11,838 | 11,838 |
| 2018 | 125.8 | 12,692 | 9,912 | 9,913 |
| 2019 | 157.7 | 12,747 | 12,371 | 12,373 |
| 2020 | 150.3 | 12,905 | 11,646 | 11,650 |

Agreement to rounding on all six. The earlier discrepancy was entirely the
submitted-versus-sold distinction: fruit is submitted to the packhouse, and some
is lost to rejection and grade-out before sale.

**Decision:** keep using published yield. Where it must be recomputed for seasons
that do not publish it, the numerator is **trays submitted**, and any series
mixing submitted-based and sold-based yield is flagged rather than concatenated.

**Rows affected:** none. This corrects a stated reason, not a data operation.

**Reversible:** n/a.

## 2026-08-27, Fresh Facts 2023 and 2024 publish yield values in the Hectares row

**Context:** the 2023 edition changed layout, dropping the `Yield (trays/ha)` and
`Trays submitted` rows and renaming `Area planted# (ha)` to `Hectares`. Reconciling
it against the 2020 edition on the two seasons they share:

| Field | 2018/19 | 2019/20 | Agrees? |
|---|---|---|---|
| Growers | 2,756 / 2,756 | 2,792 / 2,792 | yes |
| Trays sold | 148.8 / 148.843 | 145.2 / 145.223 | yes |
| OGR per ha | 96,033 / 96,033 | 107,142 / 107,142 | yes |
| **Area vs Hectares** | **12,747 / 12,373** | **12,905 / 11,650** | **no** |

Every field matches exactly except one; and the 2023 edition's `Hectares` figure
is precisely the 2020 edition's **yield** for the same season (12,373 and 11,650).
That is not a revision; it is the wrong row.

**Scope of the defect.** The rolling five-column window carries it forward, so it
affects the leading columns only:

- 2023 edition: 2018/19 and 2019/20 corrupted
- 2024 edition: 2019/20 corrupted
- 2025 edition: **clean**: the affected seasons have rolled out of the window

**Decision:** for 2018/19 and 2019/20 hectares, take `Area planted# (ha)` from the
2019 and 2020 editions. For 2020/21 onward, take `Hectares` from the 2025 edition.
Never take those two seasons' hectares from the 2023 or 2024 editions.

**Confidence, stated separately for the two claims.** That 2018/19 and 2019/20 are
corrupted is **certain**, the values match the prior editions' yield exactly, to
the digit, twice. That 2020/21 onward is *not* corrupted is **inference**: read as
hectares the series grows monotonically 12,072 to 15,425, consistent with the
SunGold licence releases, whereas read as yield it would require producing area to
fall 15 percent between 2021/22 and 2022/23, which did not happen. The residual
yields under the accepted reading also reproduce the poor 2022/23 season, which is
independently well documented. This should be confirmed against NZKGI's published
hectare figures before it appears in the README.

**Rows affected:** 2 season-values reassigned; 0 dropped.

**Alternative considered:** taking the most recent edition's value throughout, per
the usual "latest wins" rule. Rejected, here the later edition is the wrong one,
which is exactly why the overlap check exists rather than a blanket recency rule.

**Reversible:** yes; every edition's extraction is retained with its source year.

## 2026-08-27. Cross-edition reconciliation results, and a bug of our own

**Context:** `src/freshfacts.py` now extracts all 9 usable editions and
`src/freshfacts_reconcile.py` reconciles them. 92 of 115 canonical values (80 per
cent) are independently confirmed by two or more editions.

**Disagreements found, all retained rather than silently resolved:**

| Season | Field | Published values | Resolution |
|---|---|---|---|
| 2015 | yield trays/ha | 8,706 then 8,662 in four later editions | later value |
| 2015 | trays submitted | 97.8 then 97.3 in four later editions | later value; this is what drove the yield revision |
| 2018 | packhouses | 56 (2018 ed.) then 47 (2019 ed.) | later value |
| 2010 | trays sold | 96.5, then 98.5 in the 2018 and 2019 editions, then 96.5 again | later value, but flagged: a restatement that was itself reverted |

**A defect in our own extractor, recorded because it would have been invisible.**
The volume row in the 2023 to 2025 layout is labelled `(3.6kg trays sold)`. The
first pass read numbers from the whole line, so `3.6` became the first cell and
**every layout-B season shifted by one column**, the 2025 season was assigned
135,643 thousand trays instead of 193,006. Nothing errored. It surfaced only
because the reconciler reported an implausible value of 3.6 thousand trays for
season 2021.

The fix strips the row label before reading cells, and
`tests/test_freshfacts.py::TestCells::test_label_number_must_not_become_a_cell`
asserts both the correct behaviour and what the bug produced, so a regression
fails loudly.

**Consequence for the outcome variable.** Published yield in trays per hectare
exists only to season 2020. Seasons 2021 to 2025 must use either OGR per hectare
(published throughout, but a dollar figure confounded by price and exchange rate)
or a yield recomputed from trays **sold** per hectare; which is a different basis
from the published submitted-per-hectare figure and must not be concatenated with
it. This is now the main open modelling question and is recorded in
docs/BACKLOG.md.

**Rows affected:** 3 rejected as the wrong row, 4 revisions recorded, 0 dropped.

## 2026-08-27, Zespri annual reports become the primary outcome source

**Context:** the open question left by the Fresh Facts extraction was that
published yield in trays per hectare stops at season 2020, leaving seasons 2021
to 2025 with only OGR per hectare (a dollar figure, confounded by price and
exchange rate) or a sold-basis yield that cannot be concatenated with the
submitted-basis series.

Fresh Facts names *Zespri Annual Reports* as the source for its kiwifruit sector
table. Going to that primary source resolves the question outright. Nine annual
reports were downloaded from zespri.com, no registration required. Their
**New Zealand Kiwifruit Industry Statistics** page publishes
`Production per hectare (trays submitted)` for every season, exactly the measure
Fresh Facts used before dropping it.

**Decision:** Zespri annual reports are the primary source for kiwifruit
outcomes. Fresh Facts is retained as an independent check and fills the pre-2016
seasons Zespri's tables do not reach. `src/outcomes.py` builds the canonical
table and records, per value, which source it came from and whether the other
source confirmed it.

**Result:** `yield_trays_per_ha` on the trays-submitted basis is now unbroken for
seasons 2016 to 2025, with 2000, 2005, 2010, 2014 and 2015 from Fresh Facts.
The measure does not change across the series.

**Cross-source agreement:** 49 of 50 overlapping values agree. Ten of those agree
only once publication rounding is allowed for, Fresh Facts gives volumes in
millions to one decimal where Zespri gives exact thousands, so 117.1 against
117,094 is a precision difference, not a disagreement. The tolerance is applied
per field and the distinction is recorded, because conflating rounding with a
real conflict would have buried the one conflict that matters.

**Rows affected:** 0 dropped. 1 value (season 2021 producing hectares) taken from
Zespri in preference to Fresh Facts.

**Reversible:** yes; both extractions are retained with their source.

## 2026-08-27. CORRECTION: the Fresh Facts hectares defect runs one season deeper

**Context:** the earlier entry on this defect resolved seasons 2018/19 and
2019/20 as certainly corrupted, and inferred that 2020/21 onward was probably
sound on the grounds that the series grows monotonically and matches the SunGold
expansion. That entry explicitly flagged the second half as inference and said it
should be confirmed against published hectare figures before use.

**It has now been confirmed, and the inference was wrong for season 2021.**

Zespri publishes producing hectares for 2020/21 as **13,334**. Fresh Facts
publishes **12,072**; which is precisely Zespri's *production per hectare* for
that season. So the row shift affects **three** seasons, not two:

| Season | Fresh Facts "Hectares" | Zespri producing ha | Zespri yield | Verdict |
|---|---|---|---|---|
| 2019 | 12,373 | 12,747 | 12,373 | defect |
| 2020 | 11,650 | 12,905 | 11,650 | defect |
| **2021** | **12,072** | **13,334** | **12,072** | **defect** |
| 2022 | 13,610 | 13,610 | 13,518 | correct |
| 2023 | 14,512 | 14,512 | 12,080 | correct |
| 2024 | 14,664 | 14,664 | 9,469 | correct |
| 2025 | 15,425 | 15,425 | 12,838 | correct |

**Why the automatic detector missed 2021.** `detect_row_shift` works by testing
whether a later edition's hectares figure equals an earlier edition's yield for
the same season. Fresh Facts never published a yield for season 2021, the row
was dropped before that season entered the window, so there was nothing to
compare against. The detector was not wrong; it was blind, and it was blind in a
way that could not be seen from inside Fresh Facts alone.

**The general lesson, which belongs in the write-up.** Internal consistency
checking has a ceiling. Reconciling a source against itself catches what the
source contradicts, and nothing else. Only the primary source settled this.

**Rows affected:** 1 additional value rejected (season 2021 hectares).

**Reversible:** yes.

## 2026-08-27. Analysis grain: Bay of Plenty primary, national sensitivity

**Context:** issue A1. The outcome variable exists only at national x season
grain (n = 10 usable seasons), while climate is available per region. There is no
published regional kiwifruit yield series.

**Decision:** run the primary analysis on **Bay of Plenty climate against
national yield**, on the stated ground that Bay of Plenty is the large majority
of national kiwifruit production. Repeat with a **national aggregate over
kiwifruit-growing regions** as a sensitivity check, and report both.

**Why both:** a single specification leaves the reader unable to tell whether a
finding is a property of the data or of the region chosen. If the two agree on
sign and rank, the result is not an artefact of that choice. If they disagree,
that disagreement is itself the finding.

**Alternative considered:** hectare-weighted national aggregation using the Fresh
Facts 2022 regional snapshot as fixed weights. Rejected as the primary because
the weights are a single-year snapshot applied across a decade in which planted
area grew 28 percent unevenly by region. `src/regions.py` instead includes or
excludes whole regions by whether Fresh Facts lists kiwifruit among their crops,
because a weight of nearly zero and a weight of zero make the same claim and the
second needs no unsourced number.

**Rows affected:** none yet; this governs the feature build.

**Reversible:** yes. `src/regions.py` exposes `primary_points()` and
`sensitivity_points()` so the specification is one call, not a rewrite.

## 2026-08-27. Growing-season window and the harvest offset

**Context:** a southern-hemisphere season spans two calendar years and needs a
stated convention. Zespri and Fresh Facts both label a season by the year it ends
in, with the season ending 31 March.

**Decision:** for season Y the growing window runs **1 June (Y-2) to 30 June
(Y-1)**, thirteen months, opening a full winter before budbreak because
kiwifruit budbreak depends on accumulated winter chill. Four phases: winter
chill, budbreak and flowering, fruit fill, harvest.

**The offset is inferred, not quoted.** No Zespri document found states the
harvest-to-season mapping outright. Three things support season Y being the crop
picked in autumn of Y-1:

1. The 2023/24 report cites "difficult growing conditions" and less New Zealand
   fruit; season 2024 yield is 9,469 trays/ha, the lowest in the series. Under
   this offset that crop's fruit-fill window contains February 2023 and Cyclone
   Gabrielle.
2. The 2024/25 report cites "improved growing conditions" and "largely favourable
   weather"; season 2025 recovers to 12,838 on a record 193 million trays,
   matching the widely reported record 2024 harvest.
3. A March-to-June harvest falls almost entirely inside the April-to-March year
   ending the following March.

`src/seasons.py::shift_seasons` exists so the whole analysis can be re-run at
offset -1 and +1 and the associations compared. If a finding survives all three
the assumption is not carrying it; if it does not, that is the finding. Recorded
as open in docs/ISSUES.md.

**Rows affected:** none yet.

**Reversible:** yes, by construction.

## 2026-08-27. Regional production found; the panel is region x season x variety

**Context:** issue A1 recorded that no public source published kiwifruit yield by
region and season, and the analysis grain was set to national accordingly. That
was wrong. Zespri's annual reports carry a **Regional Production Analysis** page
with producing hectares and tray equivalents supplied per hectare, by region and
variety, Bay of Plenty split into six districts.

**Decision:** `src/regional_production.py` is the source of the outcome panel.
Grain is **region x season x variety**. Three reports (2023, 2024, 2025) each
carry four seasons and overlap, covering seasons 2020 to 2025.

**Validation.** Cross-report conflicts: 0 after three extraction defects were
fixed (see below). Two independent reconciliations both pass to within 1 hectare,
which is the published rounding:

| Check | Result |
|---|---|
| Sum over regions vs national producing hectares (different page, extracted separately) | within 1 ha in all 5 overlapping seasons |
| Bay of Plenty parent row vs sum of its 6 districts | within 1 ha in all 5 seasons |

**Three extraction defects found and fixed, all silent:**

1. The 2023 report prints `Zespri SunGold Kiwifruit1` with a footnote marker, so
   the variety header did not match and every SunGold row was attributed to
   Organic Green above it.
2. The 2024 report's page is **two-column**, and pdfplumber splices the left and
   right rows into single lines. The page is now re-read by cropping to each half.
3. The table closes with an **All Zespri Kiwifruit** total that is not prefixed
   `Zespri <variety>`, so all of its rows were attributed to RubyRed. It is now
   captured as its own variety level, which is also the aggregate the analysis
   primarily wants.

Conflicts fell 198 -> 74 -> 0 as each was fixed. Every one produced plausible
numbers in the wrong place rather than an error.

**Rows affected:** none dropped. 1,832 values extracted, 425 non-null yields.

**Consequence for the earlier grain decision:** the Bay of Plenty primary /
national sensitivity specification is retained as a robustness check, not as the
only available design. n is no longer 10.

**Reversible:** yes; extraction is per-report and the source column is retained.

## 2026-08-27. Yield comes from the regional page; OGR-derived yield becomes a check

**Context:** two routes to variety-level yield now exist. `src/varieties.py`
derives it as orchard gate return per hectare divided by return per tray.
`src/regional_production.py` reads tray equivalents per hectare as published.

**Decision:** the **published** figure is the outcome. The derived figure is
retained as an independent validation, and `src/varieties.py` keeps orchard gate
return as an economic outcome in its own right, the regional page reports volume
only, and a season can be strong on yield and weak on returns.

**Validation result**, 20 overlapping variety-seasons:

| | |
|---|---|
| Agree within 7 percent | 17 of 20 |
| Mean absolute gap | 3.3 percent |
| Direction | derived sits 1-3 percent **high**, consistently |
| Outlier | RubyRed 2024, -28 percent |

The consistent positive bias is a basis difference between a return-weighted and
a supply-weighted denominator, not error. The single outlier is the exact
variety-season where the publishers disagree on per-tray return, 18.87 against
26.34, the lower figure carrying a footnote marker. A second method that agrees
to 3 percent across five varieties and diverges only where a known source
conflict sits is worth more than either method alone.

**Rows affected:** none. This assigns roles to two existing tables.

**Alternative considered:** deleting `src/varieties.py` as superseded. Rejected,
it would discard the OGR series and the only independent check on the published
yield.

**Reversible:** yes.

## 2026-08-27. Climate features: bases, chill estimation, and what the chill number can carry

**Context:** features are built per district, per season, over the four phases in
`src/seasons.py`, from Open-Meteo daily reanalysis (primary per 2026-08-26).

**Growing degree days.** Base 10 C, the value most commonly used for *Actinidia*
in New Zealand work. It is a convention, not a measurement. `FeatureSpec.gdd_base`
makes the analysis re-runnable at other bases; a finding that holds only at one
base is a property of the base, not of the crop.

**Winter chill.** Chill is conventionally counted in hours at or below 7.2 C and
reanalysis has no hourly data, so hourly temperature is estimated from the daily
range by a two-piece sine (minimum at 06:00, maximum at 14:00). That estimate was
validated rather than assumed, in two separate steps.

**Step 1, is the method sound?** Real sub-daily station observations against the
sine estimate applied to that same station's own daily range, so the data source
is held fixed and only the method is under test:

| Station | Readings/day | Daily correlation | Daily MAE | Season total |
|---|---|---|---|---|
| Christchurch | 48 | 0.914 | 2.18 h | **-10.4 %** |
| Tauranga | 24 | 0.915 | 0.93 h | **-3.9 %** |

The method tracks day-to-day variation well and **under-counts totals
consistently**, by 4 to 10 percent.

**Step 2, is reanalysis plus the method sound?** Station daily range against
reanalysis daily range, both through the same sine:

| Station | Mean seasonal gap | Range across seasons | Mean tmin bias |
|---|---|---|---|
| Tauranga | +17 % | -1 % to +43 % | -0.68 C |
| Gisborne | -10 % | -26 % to +10 % | +0.23 C |
| Hastings | -3 % | -11 % to +12 % | +0.16 C |
| Christchurch | +5 % | -10 % to +16 % | +0.48 C |

**Decision, and the constraint it puts on every chill finding.** Chill hours are
used as a **relative** measure, how one season compares with another at the same
place, and **not** as an absolute count. The two error sources together put
roughly 20 percent uncertainty on a seasonal total, with site-specific direction.
Any claim of the form "this district received fewer than N chill hours, below the
requirement for budbreak" is therefore **not supportable by this data**, and must
not be written. Season-to-season ranking within a district is supportable;
cross-district comparison is weaker; absolute thresholds are out of reach.

**Rows affected:** none dropped. Every feature row carries `gdd_base_c`,
`chill_threshold_c` and a `complete` flag.

**Reversible:** yes; bases and thresholds are parameters.

## 2026-08-27. Katikati climate point moved off the harbour margin

**Context:** Katikati's original point (-37.55, 175.92) resolved to 1 m DEM
elevation with mean winter minima of 8.44 C, against 6.67 C at Whakatāne and
7.06 C at Te Puke. A 1.8 C gap between neighbouring Bay of Plenty districts is
not credible as climate. The point sat on the Tauranga Harbour margin, and open
water holds overnight temperature.

**Decision:** moved to (-37.58, 175.90), about 42 m elevation on the orchard
plain inland of the estuary.

**How the new point was chosen, and how it was not.** On geographic grounds only:
Katikati's orchards are on the plain, not the tideline. Six candidate coordinates
were probed and the temperatures they returned were **not** used to select
between them, tuning a coordinate until it yields an expected temperature is
p-hacking with geography, and would have produced a feature that confirms
whatever was expected of it.

**Effect, stated including what it did not fix.** Winter minima fall about 0.3 C
and chill hours rise from a range of 59-347 to 150-392, which is inside the
spread of the other five districts. It does **not** close the gap to Whakatāne.
Open-Meteo applies a lapse-rate correction from the requested point's DEM
elevation, so the 41 m move accounts for roughly 0.3 C and no more; the remainder
is the grid cell's maritime character, which no coordinate choice within the
district can remove and no station exists to adjudicate. Recorded as E15.

**Rows affected:** Katikati's reanalysis re-pulled, 4,464 days per source.

**Reversible:** yes; the previous coordinate is in the comment at the point.

## 2026-08-27. Identifiability assessed before any model was fitted

**Context:** the joined panel has 320 rows. That number is misleading and the
degree of misleading is measurable, so it was measured first.

Each climate feature's variance was decomposed into between-season (shared by
all districts in a year), between-unit (a permanent district characteristic) and
residual (district-by-season idiosyncrasy). `src/identifiability.py`.

**Findings:**

| | Count | What it means |
|---|---|---|
| Season-dominated (>= 60% between-season) | 16 features | Testable only against 6 season-level outcomes. Effective n = 6, not 320. |
| District-dominated (>= 60% between-unit) | 9 features | Confounded with fixed district differences. A district fixed effect absorbs the feature along with the confounder. |
| Real district-by-season variation | a handful, dry-spell measures above all | Only here does the panel structure add anything. |

**The uncomfortable part.** *Every* winter chill measure is district-dominated:
69 percent between-unit for the chill phase, 78 percent whole-season, 83 percent
at budbreak. Chill was the feature argued hardest for on mechanistic grounds, and
it is the least identifiable thing in the dataset. "Katikati receives less chill"
cannot be separated from "Katikati differs in soil, cultivar mix, orchard age and
management". It is therefore **not reported as a climate association at all**,
and `src/analysis.py` refuses to test it rather than reporting a number that
would be read as one.

**Decision:** the identifiability table governs the analysis. Features above the
district-dominance threshold are excluded from association testing by code, not
by discipline.

**Reversible:** yes; `DISTRICT_DOMINANCE` is a parameter.

## 2026-08-27. Association results, and a pre-committed hypothesis that was wrong

**Method.** Six seasons makes asymptotic p-values meaningless, so every test is an
**exact permutation test** over all 720 orderings. The floor this imposes is
stated rather than hidden: the smallest attainable two-sided p at n = 6 is
2/720 = 0.003. A single test can reach significance; a family of 38 cannot
survive correction, which is why four hypotheses were pre-committed with
mechanisms and directions before anything was computed.

**Pre-committed results**, run separately for SunGold and Green (six seasons, ten
districts each):

| Hypothesis | Predicted | SunGold r (p) | Green r (p) | Verdict |
|---|---|---|---|---|
| Winter chill up, yield up | positive |: |: | **not testable**, district-dominated |
| Fruit-fill GDD up, yield up | positive | +0.02 (0.97) | +0.23 (0.70) | no evidence |
| Harvest rain up, yield down | negative | -0.64 (0.14) | -0.75 (0.09) | direction matches, not significant |
| Fruit-fill dry spell longer, yield down | negative | **+0.84 (0.024)** | **+0.84 (0.021)** | **direction wrong** |

**The fourth hypothesis was wrong, and being wrong is the finding.** Water stress
during fruit sizing was predicted to reduce yield. The association runs the other
way, and it is the strongest pre-committed result. Bay of Plenty receives roughly
1,600 to 1,700 mm a year; drought is not the binding constraint there, excess wet
is. The prior was imported from drier growing regions without checking whether it
applied to this one.

**Exploratory:** 38 further features, **0 survive Benjamini-Hochberg at 0.05**
for either variety. The largest raw associations are all rainfall-negative or
dryness-positive: fruit-fill rain -0.91 (SunGold) and -0.95 (Green), budbreak
rain -0.85 and -0.90, fruit-fill sunshine +0.89 and +0.91.

**Why the apparent consistency is weaker than it looks.** Rainfall in different
phase windows is heavily correlated within a season, so agreement across windows
is not independent confirmation; they are largely re-measuring the same wet
year. The honest reading is one suggestive signal seen several ways, not several
signals agreeing.

**Variety contrast:** across 38 features SunGold and Green agree on sign in 37
(97 percent), mean absolute gap in r of 0.075. Given the same weather the two
varieties respond alike at this resolution. That reframes the earlier observation
that Green swings roughly twice as hard season to season: the *magnitude* of its
yield change differs, the *direction of its climate response* does not.

**What may be written from this.** That growing-season wetness is negatively
associated with yield in these six seasons, as an association, with the
correction failure stated in the same breath. Not that it is established, not
that it is causal, and nothing at all about chill.

**Rows affected:** none. Analysis only.

## 2026-08-27. Leave-one-season-out: almost every association leans on 2024

**Context:** plotting figure 3 showed what the correlation coefficient had hidden.
Fruit-fill rainfall in 2024 was **907 mm**; in every other season it was 211 to
388 mm. With six points, one observation at 2.3 times the range of the rest can
manufacture a correlation on its own.

**Decision:** every association now reports a **leave-one-season-out** check,
each season dropped in turn, the weakest surviving correlation recorded, and the
season whose removal costs most named. Applied to all 38 features, not only the
ones that looked fragile; a robustness check applied selectively is not one. A
feature losing more than 30 percent of its correlation to a single season is
flagged `fragile`.

**Result, and it reframes the findings:**

| Association (SunGold) | Full r | Without most influential | Verdict |
|---|---|---|---|
| Harvest rainfall | -0.64 | **-0.006** (drop 2024) | collapses entirely |
| Whole-season rainfall | -0.84 | -0.21 (drop 2024) | fragile |
| Budbreak rainfall | -0.85 | -0.46 (drop 2024) | fragile |
| Fruit-fill sunshine | +0.89 | +0.55 (drop 2024) | fragile |
| Fruit-fill dry spell | +0.84 | +0.58 (drop 2024) | fragile |
| **Fruit-fill rainfall** | **-0.91** | **-0.71** (drop 2024) | **holds** |

For Green the same check takes fruit-fill rainfall from -0.95 to -0.48.

**2024 is the influential season almost everywhere.** It was both the wettest
fruit-fill period in the record and the worst yield, which is either the signal
or a coincidence, and six seasons cannot tell the difference.

**What may now be written.** That in these six seasons the wettest fruit-fill
period coincided with the lowest yield, and that fruit-fill rainfall retains a
substantial correlation when that season is excluded while most other features do
not. Not that a rainfall-yield relationship is established. The honest summary is
that this dataset produces **one candidate association worth testing on more
seasons**, and no findings that survive their own robustness checks.

**Rows affected:** none. Analysis and reporting only.

**Reversible:** the fragility threshold is a parameter.

## 2026-08-27. Season offset tested (E10): the assumed alignment is where the signal concentrates

**Context:** `src/seasons.py` assumes the crop reported under season Y was picked
in autumn of Y-1. That offset was **inferred** from two narrative anchors and
financial-year arithmetic, not quoted from any Zespri definition. If wrong by a
year, every association would be meaningless while still looking reasonable.

**Test:** re-ran every tracked association pairing each production season with
the climate window one year earlier and one year later.
`src/offset_sensitivity.py`.

**Result, associations collapse at both shifted offsets:**

| Feature (SunGold) | offset -1 | **offset 0** | offset +1 |
|---|---|---|---|
| Fruit-fill rainfall | -0.10 | **-0.91** | -0.03 |
| Budbreak rainfall | -0.21 | **-0.85** | -0.17 |
| Fruit-fill sunshine | +0.26 | **+0.89** | +0.05 |
| Whole-season rainfall | -0.15 | **-0.84** | +0.02 |
| Fruit-fill dry spell | +0.18 | **+0.84** | +0.40 |

Green behaves the same way: fruit-fill rainfall -0.10 / **-0.95** / +0.08.

**Reading it, including what it does not establish.** No shifted alignment
produces a stronger association than the assumed one, and the signal concentrates
sharply at offset 0. Had the assumption been wrong by a year, the strongest
associations should have appeared at -1 or +1. To that extent the offset survives
its test and the findings are not an artifact of it.

But this is **weaker evidence than it looks**, and the reason matters. Most of
these associations lean on a single season (2024, issue E20). Shifting the
alignment breaks that season's pairing, so some of the collapse at +/-1 is simply
the influential point being moved away rather than an independent confirmation of
the alignment. The test re-measures the same dependence from a different angle.
It is a pass, not a proof.

**One warning, and it is minor.** Fruit-fill growing degree days is stronger at a
shifted offset than at the assumed one (Green: -0.46 at offset -1 against +0.23
at offset 0). That feature was null at offset 0 anyway (p = 0.70), the shifted
correlation runs opposite to the pre-committed direction, and it is one result out
of fourteen comparisons. Recorded rather than dismissed.

**Caveat on comparability:** shifting costs a season of overlap, so the shifted
runs use five seasons against six. Sign and rough magnitude are what the test
compares, not exact coefficients.

**Rows affected:** none. Analysis only.

**Reversible:** yes; offsets are a parameter.
