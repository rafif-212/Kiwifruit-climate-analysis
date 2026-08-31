# Data gaps

What this analysis cannot answer, and why. Written honestly, because a gap that
goes unreported is the one that damages trust in the numbers later.

## Structural limits

### The outcome variable is national, not regional (2026-08-27)

The methodology names region and season as the two join keys, and the climate data
supports that. The outcome data does not. Both Zespri's industry statistics and
the Fresh Facts sector table report **New Zealand totals**. Fresh Facts publishes
regional horticulture hectares, but as a single 2022 snapshot with no time series
and no kiwifruit yield breakout.

No public source was found that publishes kiwifruit yield by region and season.

The analysis therefore runs at **national x season** grain for the outcome, with
**n = 10** usable seasons (2016 to 2025). Regional climate features can still be
built, but they must be related to a national outcome, and how that is done is a
stated assumption rather than a join. This is a more severe limitation than the
regional-proxy caveat below, and it is the first thing a reader should be told.

**Regional proxies, not orchard data.** This analysis works at regional and
seasonal granularity. Individual orchard practices, cultivar mix, canopy
management and postharvest handling are not observable here, and they are likely
to explain a substantial share of the variation.

## Coverage gaps

<!-- populated by src/identifiability.py and src/analysis.py -->

### Frost: resolved for 9 of 11 points, by station observation (2026-08-26)

An earlier entry here claimed reanalysis frost counts were implausible at Te Puke
and Kerikeri. **That claim was wrong and is withdrawn.** NOAA ISD station
observations show Tauranga recorded zero frost days between 2015 and August 2025,
which is what Open-Meteo reported. The coastal Bay of Plenty really is frost-free
at screen height, and the reanalysis had it right.

The real pattern only became visible once observations were in. Reproduce with
`python src/frost_validation.py`.

| Place | Station match | Observed frost/yr | Open-Meteo | NASA POWER |
|---|---|---|---|---|
| Cromwell | proxy, 35 km | **47.7** | 23.0 | 111.6 |
| Christchurch | exact | **33.2** | 18.6 | 8.8 |
| Hamilton | poor, 2021+ | **12.3** | 0.8 | 0.0 |
| Motueka | proxy, 35 km | **3.8** | 1.1 | 0.0 |
| Hastings | near, 20 km | **3.7** | 0.9 | 0.0 |
| Gisborne | exact | 0.0 | 0.0 | 0.0 |
| Katikati | proxy, 30 km | 0.0 | 0.0 | 0.5 |
| Kerikeri | poor, 2020+ | 0.0 | 0.0 | 0.0 |
| Tauranga | exact | 0.0 | 0.0 | 0.0 |
| Te Puke | proxy, 25 km | 0.0 | 0.2 | 0.2 |

Where frost does not occur, all three sources agree. **Where frost does occur,
Open-Meteo under-counts it by between 2x and 15x**, and the shortfall grows with
how much frost there actually is. NASA POWER is not merely biased but
directionally inconsistent: 2.3x over at Cromwell, 3.8x under at Christchurch.

The mechanism is grid smoothing. Daily minimum temperature from Open-Meteo
correlates with the station at 0.79 to 0.86 everywhere, so the product tracks
day-to-day variation perfectly well. What it cannot do is reproduce the tail. A
9 km cell reports an area-averaged minimum; radiative frost forms in still air in
hollows tens of metres across.

**The distinction that follows, and it governs the whole feature build:**
reanalysis is fit for features that integrate the middle of the distribution
(growing degree days, mean and total rainfall, sunshine) and unfit for features
that count threshold crossings in the tail (frost days, and by the same argument
any hot-day or chill-hour count defined by a cutoff). Frost days is therefore
computed **only** from ISD station observations, never from reanalysis, and is
absent for any place with no station.

### Frost gaps that remain

**Marlborough has no frost series at all.** NCEI lists BLENHEIM AERODROME (ISD
935770) with a single day of record, in 2002. There is no substitute in the open
networks. Marlborough carries no frost feature, and any finding involving frost
excludes it.

**Central Otago's frost figure is a lower bound.** Cromwell is served by
Queenstown Aerodrome, 35 km away, 151 m higher, and beside a large lake. Lakes
moderate overnight minima, so the Cromwell basin almost certainly frosts *more*
than the 47.7 days/yr recorded at Queenstown. The number is directional evidence
that Open-Meteo's 23.0 is far too low; it is not an estimate of Cromwell.

**Northland and Waikato have short records.** Kerikeri begins May 2020 and
Hamilton August 2021, so both cover roughly four seasons against ten elsewhere.
Season-on-season comparisons involving them rest on far less data and are
reported with that stated.

**Station minima are warm-biased by sampling.** Most New Zealand ISD sites report
3-hourly, not hourly (median 8 observations per day; Christchurch and the newer
AWS sites manage 24 or 48). A daily minimum drawn from 8 observations can miss
the true pre-dawn low. Observed frost counts are therefore themselves slight
under-counts, which widens rather than narrows the gap against Open-Meteo. The
`n_obs` and `sparse_day` columns travel with every station row so this stays
auditable.

**These are airport stations, not orchards.** Every caveat above sits on top of
the structural limit already stated: none of this is orchard data.

### Central Otago rainfall is still unresolved (2026-08-26)

NASA POWER places Cromwell at 786 m against a true valley-floor elevation nearer
200 m, and returns a mean daily minimum 4.26 C colder than Open-Meteo. But
Open-Meteo is not trustworthy here either: it implies roughly 1,013 mm of rain a
year at Cromwell, whereas Central Otago is one of the driest districts in the
country. Both products appear to be missing the rain shadow entirely. Confirm
against NIWA normals, then treat Central Otago as excluded rather than uncertain.

The same failure mode, less severely, affects Blenheim (a 391 m elevation gap and
a 19 percent rainfall disagreement). Inland basins ringed by mountains are where
coarse grids break down.

Station observation does **not** rescue rainfall the way it rescued frost. NOAA
ISD carries precipitation in its AA1 field, but for Queenstown it is unusable:
2016 yields a plausible 726 mm/yr, while 2020 implies 13,644 mm/yr from
overlapping accumulation periods and 2024 has three 24-hour reports in the entire
year. Rainfall in Central Otago remains an open gap, and NIWA CliFlo is currently
the only route to closing it.

### Rainfall carries a large and region-dependent uncertainty (2026-08-26)

Annual rainfall disagreement between the two products, by place: Christchurch
+41 percent, Te Puke -28 percent, Motueka and Katikati -19 percent, Tauranga and
Kerikeri -15 percent, Hastings +13 percent. Only Hamilton and Gisborne agree to
within 3 percent.

Every rainfall-derived feature inherits this, longest dry spell most of all,
since it depends on the daily zero-rain threshold rather than on a total that
can average out. Dry-spell results are reported with the disagreement stated
alongside them.

### What agreement does and does not prove

Where the two products agree, that is weak evidence, not confirmation. They share
lineage in satellite and station assimilation and can be wrong in the same
direction. Only NIWA station observations can adjudicate, which is why CliFlo
remains on the acquisition list even though the analysis is no longer blocked
waiting for it.

## Excluded regions and seasons

<!-- populated by src/features.py -->

## What orchard-level data would make possible

<!-- written at the end of the project -->
