# 0003. Batch ingestion, not event-driven

**Status:** Accepted
**Date:** 2026-08-26

## Context

Event-driven ingestion: queues, webhooks, per-record triggers: is a common
requirement in data engineering roles, and it is tempting to build one to
demonstrate familiarity. The question is whether it fits these sources.

Publication cadence of the five sources:

| Source | Cadence | Latency that matters |
|---|---|---|
| Fresh Facts | **annual**, one PDF | none; a season is analysed months after harvest |
| NZKGI performance report | **annual** | none |
| Stats NZ `AGR_AGR_002` | annual to quarterly | none |
| Open-Meteo / NASA POWER archive | daily, with a multi-day reanalysis lag | none |
| NOAA ISD | daily, archive lags roughly a year | none |

The outcome variable is published **once a year**. The analysis is
region-by-season. There is no decision anywhere in this project that changes
because data arrived an hour sooner.

## Decision

Ingest in **batch**, orchestrated by scheduled Dagster assets. Full refresh for
the annual sources; incremental by date partition for the daily ones.

Record this as a decision rather than a default, so that the absence of streaming
machinery reads as a choice.

## Alternatives rejected

**Event-driven ingestion (EventBridge, SQS, webhooks).** No source emits events.
Building it would mean manufacturing a trigger to consume, a poller pretending to
be a producer. That is theatre, and it inverts the cost/benefit: real operational
complexity for zero latency benefit on annually-published data.

**Streaming (Kafka, Kinesis).** Same objection, larger.

**Manual scripts on demand.** What the project does today. Rejected because it is
not reproducible on a schedule and produces no run history.

## Consequences

**Accepted costs.** No sub-daily freshness. If a source began publishing
continuously, this design would need revisiting: the trigger for that is
recorded below.

**What it buys.** The pipeline is simple enough to be read end to end, and every
run is reproducible from a date partition.

## What would justify changing this

Stated so the decision is falsifiable rather than a preference:

1. A source begins publishing more than daily, **and**
2. a downstream consumer acts on the data within that window.

Both conditions, not either. In the Zespri fruit-quality context this ADR's
reasoning was written against, condition 1 could plausibly hold for packhouse or
coolstore telemetry: sensor readings from storage do arrive continuously, and a
storage-rot intervention is time-sensitive. That is a genuinely different problem
from regional seasonal climate, and would warrant a genuinely different design.
