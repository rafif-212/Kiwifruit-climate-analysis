# Methodology and working rules

The standards this project is held to. They were set before the analysis started,
and they are why the findings ended up weaker, and better founded, than the first
correlations suggested.

## The question

Which growing-season climate conditions track with variation in New Zealand
kiwifruit yield, and where is the data too thin to say?

The second half is not a hedge. A result that cannot be supported is a finding,
and this project reports several.

## The rules

**1. Data is never invented.** No synthetic rows, no plausible numbers filled
into a gap, no guessed value to make a join work. A missing source is named as
missing. See [DATA_SOURCES.md](DATA_SOURCES.md).

**2. Records are never silently dropped.** Filtering is fine. Unlogged filtering
is not. Every exclusion carries a quality flag and a count.

**3. Every cleaning decision is written down** in [DECISIONS.md](DECISIONS.md):
what changed, why, how many rows it touched, and what the rejected alternative
was.

**4. Headline figures are recomputed independently.** Here that is structural
rather than a one-off check. Two publishers report the same outcome values, and
all 50 overlapping figures are compared.

**5. No secrets in code.** Credentials live in `.env`, which is gitignored, are
read with `os.environ.get()`, and fail loudly when absent.

**6. Correlation is not causation**, and this dataset cannot establish it.
Findings are written as associations.

**7. Regional proxies are not orchard data.** The granularity is stated plainly,
along with what orchard-level data would add.

**8. Every problem is written down when it is found**, in
[ISSUES.md](ISSUES.md). Defects in this code, errors in reasoning later
corrected, defects in the published sources, and open limitations. A claim that
turns out to be wrong is not quietly edited away. It is recorded with what was
claimed, why it was wrong, and where it was corrected.

**9. Nothing unvalidated is used.** Where a measure has to be estimated rather
than read, winter chill hours for instance, the estimate is checked against real
observations first. Its error budget then constrains how any finding built on it
may be worded.

## Repository structure

```
data/raw/          Source files as downloaded. Read-only, never edited. Gitignored.
data/interim/      Per-source cleaned outputs. Gitignored.
data/processed/    Modelled tables as parquet. Gitignored.
src/               The pipeline. All logic lives here.
tests/             122 tests, run with pytest.
outputs/figures/   Exported charts, PNG and SVG.
docs/              Sources, decisions, issues, gaps, architecture records.
```

## Pipeline sequence

Each module runs standalone and prints what it did.

| Stage | Modules |
|---|---|
| Acquire | `pull_climate` · `pull_stations` · `pull_documents` |
| Extract | `freshfacts` · `freshfacts_reconcile` · `zespri` · `regional_production` · `varieties` |
| Reconcile | `outcomes` · `source_comparison` |
| Validate | `frost_validation` · `chill_validation` |
| Model | `features` · `panel` |
| Analyse | `identifiability` · `analysis` · `offset_sensitivity` |
| Report | `figures` |

The narrative lives in the module docstrings rather than in notebooks. Why chill
was withheld, why the Katikati point moved, why a pre-committed hypothesis came
out backwards. That is a deliberate departure from the original plan, which
called for six numbered notebooks. The reasoning belongs next to the code that
implements it, where it is covered by tests and cannot drift out of date.

## Technical conventions

- Python 3.11+. pandas, numpy, matplotlib, scipy, pyarrow, pdfplumber, pytest.
- Static figures in `outputs/figures/` are the deliverable. No dashboard.
- **Region is the join key.** One canonical list in `src/regions.py`, every source
  mapped onto it, unmapped values raise rather than pass through.
- **Season is the second key.** The growing-season window is defined explicitly in
  `src/seasons.py`, because a southern-hemisphere season spans two calendar years.
  The harvest-to-season offset is tested at plus and minus one year rather than
  assumed.
- Intermediate outputs as parquet, not CSV.
- Any estimate carries its precision alongside it.

## What done looks like

- [x] A pipeline that runs top to bottom from a clean checkout, no manual steps
- [x] Every cleaning and modelling decision logged in `DECISIONS.md`
- [x] `DATA_GAPS.md` naming what could not be answered, and why
- [x] `ISSUES.md` recording every defect and corrected error, mine and the sources'
- [x] Identifiability assessed before any model is fitted
- [x] Leave-one-out and offset sensitivity run on every association
- [x] A README under 1,000 words of prose: question, method, findings as
      associations with their confidence, gaps, and what orchard-level data would
      make possible
- [x] Figures exported at publication quality, PNG and SVG
- [x] Full test coverage of the extraction and inference machinery

## When blocked

Do not work around a missing dataset. Do not substitute a different source
without saying so. Do not soften a finding to make the story tidier. A smaller
honest result is the point.
