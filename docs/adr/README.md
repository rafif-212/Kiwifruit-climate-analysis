# Architecture Decision Records

One file per decision, numbered, immutable once accepted. A decision that is
later reversed is not edited or deleted, a new ADR supersedes it and both stay
in the repo, so the reasoning at the time remains legible.

This is the architectural counterpart to `docs/DECISIONS.md`. The split:

- `docs/DECISIONS.md`, decisions about **the data**: what was cleaned, excluded,
  flagged or reconciled, with row counts.
- `docs/adr/`, decisions about **the system**: what it is built from, how it is
  shaped, and what was rejected.

## Format

Each record states: context, the decision, the alternatives that were rejected
and why, and the consequences accepted in exchange. Consequences are stated
including the bad ones. An ADR listing only benefits is marketing, not a record.

A record marked **Proposed** is a decision taken but not yet implemented. It is
published so the reasoning is on record, not to imply the thing exists.

## Index

| # | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-duckdb-and-dbt-for-transformation.md) | DuckDB and dbt for the transformation layer | Proposed |
| [0003](0003-batch-not-event-driven.md) | Batch ingestion, not event-driven | Accepted |
| [0004](0004-scd2-station-dimension.md) | Type 2 slowly changing dimension for climate stations | Proposed |
| [0005](0005-local-storage-cloud-portable.md) | Local storage, cloud-portable, not cloud-deployed | Accepted |
