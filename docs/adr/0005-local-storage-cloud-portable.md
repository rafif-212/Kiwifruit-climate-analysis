# 0005. Local storage, cloud-portable, not cloud-deployed

**Status:** Accepted
**Date:** 2026-08-26

## Context

Data engineering roles commonly ask for AWS: S3, Lambda, DynamoDB, EventBridge,
SQS. A portfolio project can either deploy to a cloud account or not, and the
choice is usually made for signalling reasons rather than technical ones.

This project's total footprint is 55 MB of raw data and roughly 100,000 rows. It
runs end to end on a laptop in minutes.

## Decision

Store locally as partitioned parquet under a **path-configurable** root, so that
local paths and object-store URIs are interchangeable at the configuration layer
rather than in code. Do not deploy to a cloud account.

Concretely: no module constructs a path with a hardcoded prefix. Storage roots
come from configuration, and the I/O layer accepts anything fsspec resolves:
`./data/raw`, `s3://bucket/raw`, `az://...`, without a code change.

## Alternatives rejected

**Deploy to AWS to demonstrate AWS.** Rejected. Wiring Lambda and DynamoDB into a
pipeline that needs neither produces an architecture an interviewer can dismantle
with one question, "why is this in DynamoDB?", and there is no good answer when
the honest one is "to have used DynamoDB". It also incurs ongoing cost for a
repository that should stay runnable indefinitely.

**Claim cloud experience without evidence.** Not an option.

**LocalStack.** Emulates the APIs without the operational reality, the part that
is actually hard. Adds a heavyweight dependency to simulate a need that does not
exist.

## Consequences

**Accepted costs, stated plainly.** This project does not evidence hands-on AWS
operation. It should not be presented as though it does, and this record is the
place that says so.

**What it buys.** Anyone can clone and run it with no account, no credentials and
no spend; which is what makes it reviewable at all. And the portability
constraint is a real design discipline: forbidding hardcoded path prefixes is the
thing that actually makes a move to object storage a configuration change.

## How this would deploy to AWS

Recorded because reasoning about an architecture is worth more than a token
deployment of one.

| Local | AWS | Note |
|---|---|---|
| `data/raw` partitioned parquet | S3 with the same partition layout | fsspec, no code change |
| DuckDB file | DuckDB reading S3 directly, or Athena over the same parquet | the dbt models are portable; profile change plus dialect fixes |
| Dagster local | Dagster on ECS, or Step Functions | asset graph is unchanged |
| Run metadata table | same table in S3, or DynamoDB if per-run lookups dominate | DynamoDB only if access is key-value; it is not today |
| `.env` | Secrets Manager or SSM Parameter Store | the code already reads via `os.environ.get` |

The one thing that would genuinely change shape is scheduling: local cron or
Dagster's scheduler becomes EventBridge Scheduler. That is a small change, which
is the point; the architecture was chosen so that it would be.
