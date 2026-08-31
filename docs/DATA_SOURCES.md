# Data sources

All datasets are downloaded manually and placed in `data/raw/`. None of them are
committed to the repository. This file is the record of where each came from, so
the work can be reproduced.

Fill in the "Downloaded" column as sources are obtained. Nothing here is
downloaded automatically without being recorded.

---

## 1. Climate: NIWA CliFlo

**What it is:** New Zealand's national climate database. Daily and hourly station
observations going back decades.

**Access:** Free registration required at cliflo.niwa.co.nz. Register a subscriber
account, then use the query builder.

**What to pull:**
- Stations: pick 3 to 6 stations per horticultural region. Prioritise Bay of Plenty
  (Te Puke, Tauranga), then Hawke's Bay, Nelson/Tasman, Gisborne, Marlborough,
  Canterbury, Northland.
- Datatypes: daily maximum and minimum air temperature, daily rainfall, daily
  sunshine hours, and 10cm soil temperature where the station records it.
- Period: at least 2015 to present, so there are enough seasons for season-on-season
  comparison. More is better.

**Save as:** `data/raw/cliflo_<region>_<datatype>.csv`

**Watch for:** stations that opened or closed mid-period, missing days, and the
fact that CliFlo limits rows per query on a free account, so you may need several
exports per region.

**Downloaded:** [ ]

---

## 2. Horticultural production and exports: Stats NZ

**What it is:** Official production, trade and agricultural statistics.

**Access:** Aotearoa Data Explorer at explore.data.stats.govt.nz, plus the
Infoshare and downloadable tables on stats.govt.nz. No registration required.

**What to pull:**
- Agricultural production statistics: planted area and production by crop and region.
- Overseas merchandise trade: export volume and value for kiwifruit, apples and
  other horticultural commodities, by month.

**Save as:** `data/raw/statsnz_<series>.csv`

**Watch for:** series breaks when methodology changed, suppressed cells for small
counts, and region classifications that changed between census years.

**Downloaded:** [ ]

---

## 3. Sector context: MPI Situation and Outlook for Primary Industries

**What it is:** MPI's biannual report on primary sector performance, with export
revenue by sector and commentary on the season.

**Access:** mpi.govt.nz, published as PDF with accompanying data tables.

**Use for:** cross-checking your export figures, and for the narrative on what
happened in each season, which is useful when explaining an anomaly.

**Save as:** `data/raw/mpi_sopi_<year>.pdf` and any accompanying tables.

**Downloaded:** [ ]

---

## 4. Horticulture detail: Fresh Facts (Plant and Food Research)

**What it is:** Annual compendium of New Zealand horticulture: export volumes and
values by crop, planted hectares by region, grower numbers.

**Access:** freshfacts.co.nz, free PDF per year.

**Use for:** region-level planted area, which Stats NZ does not always break out
at the granularity you want.

**Save as:** `data/raw/freshfacts_<year>.pdf`

**Note:** this is PDF, so extracting tables is manual or semi-automated. Record in
`docs/DECISIONS.md` how each table was extracted and whether it was checked against
the PDF by eye.

**Downloaded:** [ ]

---

## 5. Kiwifruit industry statistics: NZKGI and Zespri

**What it is:** NZ Kiwifruit Growers Incorporated publish annual industry
statistics (grower numbers, producing hectares, tray volumes, per-hectare yields)
and Zespri's annual reports carry tray volumes and orchard gate return per hectare
by variety and season.

**Access:** nzkgi.org.nz (industry statistics / annual publications) and
zespri.com corporate annual reports. Both free, no registration. Check the exact
table names on arrival rather than trusting this description.

**Why this matters more than Stats NZ tonnage:** these give **yield per producing
hectare**, split by variety (Green/Hayward vs SunGold/G3). Total export tonnage is
dominated by planted-area growth from SunGold licence releases, so a model fitted
to tonnage will recover the licence-release schedule, not the climate. Yield per
hectare is the outcome variable that can actually move with weather.

**Save as:** `data/raw/nzkgi_<year>_<table>.csv` and `data/raw/zespri_annual_<year>.pdf`

**Watch for:** variety mix changing over time, and the Psa-V outbreak (roughly
2010-2014) which removed Hort16A from the industry entirely. Any series crossing
that period has a structural break that has nothing to do with weather. This is
the main reason the analysis window starts at 2015.

**Downloaded:** [ ]

---

## 6. Open reanalysis climate: Open-Meteo and NASA POWER

**What it is:** two independent gridded reanalysis products giving daily
temperature, rainfall, sunshine or irradiance and soil temperature anywhere in
New Zealand, from well before 2015 to near-present.

**Access:** no registration, no API key, no approval wait. Pulled programmatically
by `src/climate_sources.py`.

- Open-Meteo archive: `https://archive-api.open-meteo.com/v1/archive`
  (ERA5 family; has `sunshine_duration` and 0-7 cm soil temperature)
- NASA POWER daily point: `https://power.larc.nasa.gov/api/temporal/daily/point`
  (MERRA-2 family, agroclimatology community; irradiance in MJ/m2/day, **not**
  sunshine hours, and coarser grid)

**Save as:** `data/raw/reanalysis_<source>_<place>.csv`

**Watch for:** these are modelled, not measured. The two products disagree, the
grid cell is not the orchard, and neither has missing days, so neither can stand
in for CliFlo's station coverage record. See the 2026-08-26 entry in
docs/DECISIONS.md for the measured size of the disagreement and what it rules out.

**Licensing:** Open-Meteo data is CC-BY-4.0 (ERA5 via Copernicus, which requires
attribution). NASA POWER is freely available and asks for citation. Attribute both.

**Downloaded:** [ ]

---

## 7. Stats NZ Aotearoa Data Explorer: what is and is not keyless

`explore.data.stats.govt.nz` serves CSV downloads from the web interface with no
account at all. The **SDMX API** behind it (`api.data.stats.govt.nz`) returns the
structure catalogue keyless but rejects data queries with HTTP 401 without a free
subscription key from the Stats NZ API portal.

The dataflow relevant here is **`AGR_AGR_002`. Horticulture by Regional Council**.
Download it from the web interface unless a key has been obtained.

**Downloaded:** [ ]

---

## 8. Station observations: NOAA Integrated Surface Database

**What it is:** global hourly and 3-hourly surface observations from real weather
stations, including 54 currently reporting New Zealand sites. This is the only
open, keyless source of *observed* daily minimum temperature for New Zealand, and
therefore the only way to compute frost days honestly.

**Access:** no registration, no key.
- Station list: `https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv`
- One station-year: `https://www.ncei.noaa.gov/data/global-hourly/access/<year>/<USAF><WBAN>.csv`

Pulled by `src/pull_stations.py`; station-to-place assignments, with distance and
a match-quality judgement, are declared in `src/station_sources.py`.

**Save as:** `data/raw/station_isd_<place>.csv`

**Coverage found:** Tauranga 1990-, Gisborne 1981-, Napier 1992-, Nelson 1980-,
Queenstown 1995-, Christchurch 1953-, Kerikeri 2020-, Hamilton 2021-. **No usable
Marlborough station**. Blenheim Aerodrome has one day of record. No station at
Cromwell, Alexandra, Motueka, Te Puke or Hastings themselves.

**Watch for:** the archive currently ends 2025-08-24. Temperature arrives as
`TMP` in tenths of a degree with a quality code, and 9999 means missing. Most New
Zealand sites report 3-hourly, so daily minima are slightly warm-biased.
Precipitation (`AA1`) was tested and found unusable, see docs/DATA_GAPS.md.

**Licensing:** US Government work, free to use, citation requested.

**Downloaded:** [x] 2014-01-01 to 2025-08-24. 8 distinct stations covering 10 places (Tauranga serves Te Puke and Katikati as well): 28,793 distinct station-days, 37,253 place-days

---

## 9. Considered and rejected: GHCN-Daily

NOAA's Global Historical Climatology Network Daily is keyless and lists 15 New
Zealand stations, including TARA HILLS (NZ000937470) at 488 m in the Waitaki
basin, which looked like the answer to Central Otago. Its inventory advertises
TMIN from 1949 to 2026.

Profiling the actual file showed **zero TMIN records from 2006 to 2024**, a
19-year hole inside an advertised range, covering almost exactly the analysis
window. Gisborne Aerodrome and Christchurch are well covered but are already
served by ISD at higher frequency.

Recorded here because the metadata was misleading in a way that would have been
easy to accept, and because it is the reason coverage is profiled from the data
rather than from the catalogue.

---

## 9. Zespri Group annual reports, the primary outcome source

**What it is:** Zespri's annual reports carry a **New Zealand Kiwifruit Industry
Statistics** page with trays submitted, supplied and sold; production per hectare
on the trays-submitted basis; producing hectares; orchard gate return per
hectare; and producer counts. Each report republishes seven or eight prior
seasons, so three reports cover 2015/16 to 2024/25 with heavy overlap.

**Why this is primary:** Fresh Facts cites these reports as the source for its
kiwifruit sector table. Going direct removes a transcription step, and that step
turned out to carry a defect (see docs/DECISIONS.md, 2026-08-27).

**Access:** no registration. Index at
`https://www.zespri.com/en-NZ/publications/annualreports`; PDFs under
`/content/dam/zespri/nz/publications/annual-reports/`. Pulled by
`src/pull_documents.py`, extracted by `src/zespri.py`.

**Save as:** `data/raw/documents/zespri_annual_<season_end_year>.pdf`

**Watch for:** seasons run **descending** across the columns, the opposite of
Fresh Facts. Column count varies between seven and eight by report. The producer
row is labelled `Number of producers2`, the trailing 2 is a footnote marker and
will be read as data if the label is not consumed. Reports before 2022/23 do not
carry this statistics page.

**Licensing:** copyright Zespri Group Limited, published for public reporting.
Attribute; do not redistribute the PDFs in this repository.

**Downloaded:** [x] 9 reports, 2017/18 to 2025/26

---

## Licensing

Stats NZ and most New Zealand government data is released under Creative Commons
Attribution 4.0. NIWA CliFlo has its own terms tied to your subscriber account,
which permit research and non-commercial use. Fresh Facts is copyright Plant and
Food Research.

Attribute every source in the README, and do not redistribute the raw files in this
repository. That is why `data/` is gitignored.
