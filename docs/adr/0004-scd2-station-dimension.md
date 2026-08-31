# 0004. Type 2 slowly changing dimension for climate stations

**Status:** Proposed, decided, not yet implemented
**Date:** 2026-08-27

## Context

Every climate observation in this project is attributed to a place. But the thing
producing the observation, a station, or a reanalysis grid cell: is not stable
over the analysis window.

Observed in the data already on disk:

- **Stations appear mid-window.** Kerikeri Aero begins 2020-05-06. Hamilton AWS
  begins 2021-08-17. Both cover roughly four seasons against ten elsewhere.
- **Stations are replaced in place.** Tauranga has three overlapping NCEI records:
  TAURANGA HARBOUR (1973-1995), TAURANGA AERODROME (1949-2003) and TAURANGA
  (1990-present), at three slightly different positions and elevations.
- **Observation frequency changes.** Most New Zealand ISD sites report 3-hourly
  (median 8 observations per day), but Christchurch manages 48 and the newer AWS
  sites 24. A daily minimum from 8 samples is a weaker figure than one from 24,
  and sites have moved between regimes over time.
- **Grid cells have fixed but wrong metadata.** NASA POWER places Cromwell at
  786 m against a valley floor nearer 200 m. The attribute is stable but must be
  modelled as an attribute, not assumed.

If station identity is flattened to a single current-state row, a season-on-season
comparison silently compares observations from different instruments at different
elevations and calls the difference climate. That is the exact failure this
project exists to avoid.

## Decision

Model the station as a **Type 2 slowly changing dimension**: `dim_station`, keyed
on a surrogate `station_sk`, with `station_id` as the natural key and
`valid_from` / `valid_to` / `is_current` bounding each version.

Tracked attributes that trigger a new version: latitude, longitude, elevation,
station name, reporting frequency band, and operating status.

Facts join on `station_sk`, resolved by observation date. A fact therefore always
carries the station as it was on the day of measurement, not as it is now.

## Alternatives rejected

**Type 1 (overwrite).** Cheapest, and wrong. Overwriting Tauranga's elevation
when the site moved would retroactively restate every prior observation's
context, and the restatement would be invisible.

**Type 0 (fixed, never updated).** Would freeze Kerikeri's record as absent
forever and cannot represent a site move at all.

**Effective-dated fact columns instead of a dimension.** Denormalising elevation
and position onto every fact row works, but the count of distinct station-versions
is small and the join is cheap. A dimension keeps the version history queryable in
its own right, which is the point: "how many station changes affect the Bay of
Plenty series?" should be one query, not a scan of a fact table.

## Consequences

**Accepted costs.** Joins become surrogate-key joins rather than natural-key
joins, which is more machinery than a project of this size strictly needs. Every
fact load must resolve the correct version by date, and a bug there produces
subtly wrong attribution rather than a loud failure; so the resolution logic
carries its own tests.

**What it buys.** `docs/DATA_GAPS.md` currently states station coverage caveats in
prose. Once this is modelled, those become queryable facts: which region-seasons
are served by a station that changed mid-season, and how many. That converts a
paragraph of hedging into a number, which is a materially stronger claim.

**Supersedes nothing.**
