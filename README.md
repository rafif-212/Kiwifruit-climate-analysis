# NZ Growing-Season Climate and Kiwifruit Yield

An analysis of whether growing-season weather tracks kiwifruit yield, across ten
New Zealand districts and six seasons, built from Zespri's regional production
tables and open climate reanalysis.

One association survives its own robustness checks. Nothing reaches significance
once you correct for the number of features tested. Getting to that answer, and
being able to show why it is the right one, is what the project is about.

## Findings

**Fruit-fill rainfall is the only association that holds.** Wetter Decembers to
Februaries go with lower yield: r = -0.91 SunGold, -0.95 Green. Drop the most
influential season and it falls to -0.71 and -0.48, which is still substantial.
It does not survive correction for the 38 features tested. Confidence: low.

**Almost everything else is one season.** 2024 had the wettest fruit fill in the
record, 907 mm against 211 to 388 mm elsewhere, and the worst yield. Drop it and
harvest rainfall goes from -0.64 to -0.006, whole-season rainfall from -0.84 to
-0.21. Confidence: none. These describe 2024, not a relationship.

**Winter chill cannot be tested at all.** 69 to 83% of its variance sits between
districts rather than between seasons, so "Katikati gets less chill" cannot be
separated from "Katikati differs in soil, cultivar mix and management". The code
refuses to test it rather than printing a number that would be read as an
association.

**A pre-committed hypothesis came out backwards.** Longer dry spells during fruit
fill were predicted to cut yield. The association is +0.84, the strongest
pre-committed result. Bay of Plenty gets 1,600 to 1,700 mm a year, so drought is
not the binding constraint. The prior came from drier growing regions.

**SunGold and Green respond the same.** 37 of 38 features agree on sign, mean gap
in r of 0.075.

![Where each climate feature actually varies](outputs/figures/01_identifiability.png)

![Wetter fruit-fill periods coincide with lower yield](outputs/figures/03_rainfall_and_yield.png)

## Worth knowing before reading the numbers

- **Six seasons.** Zespri's regional production page only appears from the 2023
  report onward.
- **320 panel rows are not 320 observations.** 16 features are season-dominated,
  so effective n is 6. Another 9 are district-dominated and confounded with
  everything else that differs between districts.
- **Frost is unusable.** The two reanalysis products disagree by up to 39 times.
  Marlborough has no usable station at all.
- **Central Otago rainfall is unresolved.** Both products miss the rain shadow.
- **The season offset is inferred**, not quoted from any source. Re-running at
  plus or minus one year collapses every association, so the signal sits at the
  assumed alignment. That is a pass, not a proof.
- **Climate points are airports and grid cells, not orchards.**

## How the analysis works

Identifiability first. Every feature's variance is split into between-season,
between-district and residual before anything is fitted. That table decides what
may be asked, and it is why chill is absent.

Six seasons makes asymptotic p-values meaningless, so every test enumerates all
720 orderings. The floor is stated rather than hidden: the smallest p available
at n = 6 is 0.003.

Four hypotheses were fixed with mechanisms and directions before any association
was computed. Everything else is exploratory and carries a Benjamini-Hochberg
correction. Leave-one-season-out runs on all 38 features, not only the ones that
look fragile.

Every outcome value comes from two independent publishers. 49 of 50 overlapping
figures agree.

## Data quality findings

Reconciling the two publishers turned up a defect in Fresh Facts. The 2023 and
2024 editions print yield values in the Hectares row for three seasons, confirmed
against Zespri's own reports. The check that catches it is a rule rather than a
hardcoded fix, so a repeat is caught without a code change.

The chill-hour estimate was checked against station observations before use.
Daily correlation 0.91, but a 4 to 10% under-count and around 20% seasonal
uncertainty. No absolute chill claim is made anywhere in the project.

## Sources

| Source | Licence |
|---|---|
| [Zespri Group annual reports](https://www.zespri.com/en-NZ/publications/annualreports), regional production and industry statistics | Zespri Group Ltd, public reporting |
| [Fresh Facts](https://www.freshfacts.co.nz), Plant & Food Research / United Fresh | Plant & Food Research |
| [Open-Meteo](https://open-meteo.com) ERA5 reanalysis | CC-BY-4.0, via Copernicus |
| [NASA POWER](https://power.larc.nasa.gov) | Free, citation requested |
| [NOAA Integrated Surface Database](https://www.ncei.noaa.gov) | Public domain |

No raw data is committed. See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) for
what to download and where from.

## What orchard-level data would make possible

Every limitation above has one root: the outcome is a district average over
thousands of hectares, and the climate is a grid cell tens of kilometres wide.

Orchard-level data breaks all three constraints at once. It gives within-season,
within-district variation, the residual that barely exists here, so climate can
be separated from the district differences that currently absorb winter chill
entirely. It takes the effective sample from six seasons to thousands of
orchard-seasons, which is the difference between one candidate association and an
estimate with a usable confidence interval. And it lets fruit quality be the
outcome rather than volume, which is where the commercially interesting variation
lives.

## Running it

Acquisition, extraction, features, join, analysis and figures are complete and
tested. 122 tests. The pipeline runs top to bottom from a clean checkout, and the
reasoning behind each step lives in the module docstrings rather than in a
separate write-up.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/pull_climate.py && python src/pull_stations.py && python src/pull_documents.py
python -m src.freshfacts && python -m src.zespri && python -m src.regional_production
python -m src.features && python -m src.panel
python -m src.identifiability && python -m src.analysis
python -m src.offset_sensitivity && python -m src.figures
```

## Tooling

The code in this repository was written with AI assistance. Every analytical
decision, what was excluded and what was rejected and why, is recorded with its
alternatives in [docs/DECISIONS.md](docs/DECISIONS.md). Every error found and
corrected along the way is in [docs/ISSUES.md](docs/ISSUES.md), including the
ones that were mine.

**Documents:** [METHODOLOGY](docs/METHODOLOGY.md) ·
[DECISIONS](docs/DECISIONS.md) · [ISSUES](docs/ISSUES.md) ·
[DATA_GAPS](docs/DATA_GAPS.md) · [ADRs](docs/adr/)
