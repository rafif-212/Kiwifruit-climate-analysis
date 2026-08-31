"""Canonical New Zealand regions, and the mapping every source is forced through.

Region is a join key, so it cannot be joined on raw strings. Sources spell the
same region differently, Fresh Facts prints "Bay of Plenty/Te Moana-a-Toi",
Stats NZ prints "Bay of Plenty Region", our climate points are named after towns.
All of them resolve here or they raise.

**Unmapped regions raise.** They are never passed through, never dropped, never
guessed at. A region string nobody anticipated is a signal that a source changed,
and a silent pass-through would turn that signal into a quiet row loss at the
next join.

## What this list is for

Region **is** the join key, as originally designed. An earlier version of this
docstring said otherwise, that no regional kiwifruit yield series existed and
region was reduced to selecting a climate subset. That was issue A1, and it was
wrong: Zespri's annual reports publish producing hectares and yield by region and
variety, with Bay of Plenty split into six districts. See `src/regional_production.py`
and the C8 entry in `docs/ISSUES.md`.

So this module serves three jobs:

1. Joining Zespri's regional production to climate features on a canonical region.
2. Resolving the six Bay of Plenty **districts**, each of which is also a climate
   point, so outcome and climate meet at the same grain rather than one being
   aggregated up to the other.
3. Refusing to map Zespri's multi-council aggregates, "Lower North Island" and
   "South Island", onto a single council, which would attach a climate series to
   production it did not produce.
"""

from __future__ import annotations

import unicodedata

# New Zealand's regional councils. The canonical spelling is the one Stats NZ
# uses, with macrons, because that is the form the official classification takes.
CANONICAL_REGIONS: tuple[str, ...] = (
    "Northland",
    "Auckland",
    "Waikato",
    "Bay of Plenty",
    "Gisborne",
    "Hawke's Bay",
    "Taranaki",
    "Manawatū-Whanganui",
    "Wellington",
    "Tasman",
    "Nelson",
    "Marlborough",
    "West Coast",
    "Canterbury",
    "Otago",
    "Southland",
)

# Variant spellings actually seen in the sources, plus the obvious near-misses.
# Keys are normalised by `_normalise` before lookup, so case, macrons, apostrophe
# style and the "Region" suffix do not need separate entries.
_VARIANTS: dict[str, str] = {
    # Fresh Facts prints the English and Māori names together, slash-separated.
    "te tai tokerau": "Northland",
    "northland/te tai tokerau": "Northland",
    "tamaki makaurau": "Auckland",
    "auckland/tamaki makaurau": "Auckland",
    "te moana-a-toi": "Bay of Plenty",
    "bay of plenty/te moana-a-toi": "Bay of Plenty",
    "bop": "Bay of Plenty",
    "te tai rawhiti": "Gisborne",
    "gisborne/te tai rawhiti": "Gisborne",
    "east coast": "Gisborne",
    "te matau-a-maui": "Hawke's Bay",
    "hawkes bay": "Hawke's Bay",
    "hawke s bay": "Hawke's Bay",
    "manawatu-whanganui": "Manawatū-Whanganui",
    "manawatu/wanganui": "Manawatū-Whanganui",
    "manawatu-wanganui": "Manawatū-Whanganui",
    "manawatu": "Manawatū-Whanganui",
    "wanganui": "Manawatū-Whanganui",
    "taranaki": "Taranaki",
    "nelson/tasman": "Tasman",
    "nelson-tasman": "Tasman",
    "central otago": "Otago",
    # Zespri's own region labels, from the Regional Production Analysis page.
    "poverty bay": "Gisborne",
    "wellington/wairarapa": "Wellington",
    "wairarapa": "Wellington",
    "waikato/bay of plenty": "Waikato",
}

# Where each climate point sits. Points are named after the nearest town; this is
# the only place that mapping is defined.
CLIMATE_POINT_REGION: dict[str, str] = {
    "Te Puke": "Bay of Plenty",
    "Tauranga": "Bay of Plenty",
    "Katikati": "Bay of Plenty",
    "Waihi": "Bay of Plenty",
    "Whakatane": "Bay of Plenty",
    "Opotiki": "Bay of Plenty",
    "Gisborne": "Gisborne",
    "Hastings": "Hawke's Bay",
    "Kerikeri": "Northland",
    "Hamilton": "Waikato",
    "Motueka": "Tasman",
    "Blenheim": "Marlborough",
    "Cromwell": "Otago",
    "Christchurch": "Canterbury",
}

# The primary analysis set. Bay of Plenty is the large majority of New Zealand
# kiwifruit production, which is why national yield is regressed on Bay of Plenty
# climate rather than on a national aggregate. The share itself is not asserted
# here because no sourced figure has been extracted yet, see ISSUES.md E9.
PRIMARY_REGION = "Bay of Plenty"

# Regions where Fresh Facts lists kiwifruit among the crops grown (2025 edition,
# page 31, based on 2022 data). Used to decide which points enter the national
# sensitivity aggregate, including Canterbury or Otago climate in a kiwifruit
# aggregate would be adding noise from regions that grow almost none.
KIWIFRUIT_REGIONS: frozenset[str] = frozenset(
    {"Bay of Plenty", "Northland", "Waikato", "Gisborne", "Auckland"}
)


# The six districts Zespri reports Bay of Plenty production for. Each is also a
# climate point, so the outcome panel and the climate features share a grain here
# rather than one being aggregated up to meet the other.
BOP_DISTRICTS: dict[str, str] = {
    "Katikati": "Katikati",
    "Opotiki": "Opotiki",
    "Ōpōtiki": "Opotiki",
    "Tauranga": "Tauranga",
    "Te Puke": "Te Puke",
    "Waihi": "Waihi",
    "Waihī": "Waihi",
    "Whakatane": "Whakatane",
    "Whakatāne": "Whakatane",
}

# Zespri aggregates that are not regional councils and must not be forced into
# one. "Lower North Island" spans Taranaki, Manawatū-Whanganui and Wellington;
# "South Island" spans all seven southern councils. Mapping either to a single
# council would attach a climate series to production it did not produce.
ZESPRI_AGGREGATE_REGIONS: frozenset[str] = frozenset(
    {"Lower North Island", "South Island"}
)


class UnmappedRegion(KeyError):
    """Raised when a source region string is not recognised.

    Deliberately loud. See the module docstring for why a pass-through would be
    worse than a crash.
    """


def _normalise(value: str) -> str:
    """Lower-case, strip macrons and punctuation noise, drop a 'Region' suffix."""
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().strip()
    text = text.replace("’", "'").replace("`", "'").replace("'", " ")
    text = text.replace("_", " ").replace(",", " ")
    text = " ".join(text.split())
    for suffix in (" region", " regional council", " district"):
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip()
    return text


# Canonical names, normalised, resolve to themselves.
_LOOKUP: dict[str, str] = {_normalise(name): name for name in CANONICAL_REGIONS}
_LOOKUP.update({_normalise(k): v for k, v in _VARIANTS.items()})


def to_canonical(value: str) -> str:
    """Map any source region string to its canonical name, or raise."""
    if value is None or not str(value).strip():
        raise UnmappedRegion("empty region string")
    key = _normalise(str(value))
    if key in _LOOKUP:
        return _LOOKUP[key]
    # A slash-joined bilingual label whose halves are known individually.
    if "/" in key:
        parts = [p.strip() for p in key.split("/")]
        resolved = {_LOOKUP[p] for p in parts if p in _LOOKUP}
        if len(resolved) == 1:
            return resolved.pop()
    raise UnmappedRegion(
        f"{value!r} is not a known region. Add it to _VARIANTS in src/regions.py "
        "after confirming which canonical region it means, do not guess."
    )


def to_district(value: str) -> str | None:
    """Normalise a Bay of Plenty district label, or None if it is not one.

    Zespri prints macrons (Ōpōtiki, Waihī, Whakatāne); the climate points are
    named without them. This is the single place those two spellings meet.
    """
    key = str(value).strip()
    if key in BOP_DISTRICTS:
        return BOP_DISTRICTS[key]
    folded = _normalise(key)
    for label, canonical in BOP_DISTRICTS.items():
        if _normalise(label) == folded:
            return canonical
    return None


def is_zespri_aggregate(value: str) -> bool:
    """True for Zespri groupings that span several regional councils."""
    return str(value).strip() in ZESPRI_AGGREGATE_REGIONS


def is_known(value: str) -> bool:
    """Non-raising probe, for profiling a source before deciding what to add."""
    try:
        to_canonical(value)
    except UnmappedRegion:
        return False
    return True


def region_of_point(point: str) -> str:
    """Canonical region for one of the climate points in src/climate_sources.py."""
    if point not in CLIMATE_POINT_REGION:
        raise UnmappedRegion(
            f"{point!r} is not a known climate point. Known points: "
            f"{', '.join(sorted(CLIMATE_POINT_REGION))}"
        )
    return CLIMATE_POINT_REGION[point]


def points_in_region(region: str) -> tuple[str, ...]:
    """Climate points that sit in a region, canonicalising the region first."""
    canonical = to_canonical(region)
    return tuple(
        sorted(p for p, r in CLIMATE_POINT_REGION.items() if r == canonical)
    )


def primary_points() -> tuple[str, ...]:
    """Climate points for the primary (Bay of Plenty) analysis."""
    return points_in_region(PRIMARY_REGION)


def sensitivity_points() -> tuple[str, ...]:
    """Climate points for the national sensitivity aggregate.

    Restricted to regions Fresh Facts lists as growing kiwifruit. Points in
    regions that grow effectively none are excluded rather than down-weighted,
    because a weight of nearly zero and a weight of zero are the same claim and
    the second is easier to defend without a sourced share.
    """
    return tuple(
        sorted(p for p, r in CLIMATE_POINT_REGION.items() if r in KIWIFRUIT_REGIONS)
    )
