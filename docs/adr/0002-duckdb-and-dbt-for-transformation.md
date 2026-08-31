# 0002. DuckDB and dbt for the transformation layer

**Status:** Proposed, decided, not yet implemented
**Date:** 2026-08-27

## Context

The project has roughly 100,000 daily climate rows, ten PDF-derived outcome
series, and a handful of reference tables. Transformation logic currently lives
in Python modules under `src/`, which is fine for ingestion but poor for the
reconciliation and aggregation work ahead: the logic is hard to test in pieces,
the dependency order is implicit, and lineage exists only in the author's head.

The analysis must also stay reproducible by a reader with no infrastructure, no
credentials and no cloud account.

## Decision

Use **DuckDB** as the engine and **dbt-duckdb** as the transformation framework,
with four layers: `raw`, `staging`, `intermediate`, `marts`.

Ingestion stays in Python, it deals with HTTP, PDFs and provenance, which SQL
handles badly. Everything from typed staging onward is SQL.

## Alternatives rejected

**Postgres.** Requires a running server, which breaks "clone and run". Buys
nothing at this scale.

**Snowflake or BigQuery.** Credentials, cost and an account a reader cannot get.
A portfolio project that cannot be run by the person reading it is a screenshot.

**Spark.** 100,000 rows. Reaching for a distributed engine at this scale
demonstrates the opposite of the judgement it is meant to signal.

**Pandas throughout, no dbt.** Workable, and what the project does today. Rejected
because it leaves dependency order implicit and produces no lineage graph. The
lineage graph is a substantial part of what this layer is here to evidence.

## Consequences

**Accepted costs.** Two languages in one pipeline, and a reader must understand
the Python/SQL boundary. dbt adds a dependency and a build step. DuckDB is
single-process, so the pipeline cannot scale horizontally: acceptable, because
nothing here needs to.

**What it buys.** Declarative dependency order, a lineage graph, model-level
tests, and documentation generated from the same source as the models. The
transformation layer becomes reviewable by someone who does not read Python.

**Migration path.** dbt models are portable. Moving to Postgres, Snowflake or
DuckDB-on-S3 is a profile change plus dialect fixes, not a rewrite. This is the
main reason for choosing dbt over hand-written SQL scripts.
