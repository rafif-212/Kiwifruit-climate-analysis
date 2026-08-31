# 0001. Record architecture decisions

**Status:** Accepted
**Date:** 2026-08-26

## Context

This project already logs decisions about the data in `docs/DECISIONS.md`: what
was cleaned, excluded or reconciled, with row counts and rejected alternatives.
That discipline exists because an analyst who disagrees with a choice should be
able to find it, see the reasoning, and know what it affected.

Decisions about the **system**, what it is built from, how it is shaped, what
was deliberately not built: had no equivalent home. They were accumulating in
commit messages and in scattered prose, where they are neither findable nor
dated.

The risk is specific: an omission that was a considered judgement becomes
indistinguishable from an omission that was an oversight. "No AWS deployment" and
"no lakehouse table format" are decisions with reasons. Undocumented, they read
as gaps.

## Decision

Keep Architecture Decision Records in `docs/adr/`, numbered sequentially, one
decision per file.

Records are **immutable once accepted**. A reversal does not edit or delete the
original, a new ADR supersedes it, and both remain, so the reasoning available
at the time stays legible.

Every ADR states: context, the decision, alternatives rejected with reasons, and
consequences **including the costs accepted**. An ADR that lists only benefits is
marketing and fails review.

Where a decision is falsifiable, it says what would justify reversing it: see
ADR-0003, which names the two conditions that would make event-driven ingestion
correct here.

## Alternatives rejected

**Fold system decisions into `docs/DECISIONS.md`.** Rejected: that file is
organised around row counts and data lineage, and mixing "we chose DuckDB" into
it dilutes both. The split is by subject, data versus system.

**Commit messages and pull request descriptions.** Rejected: not findable months
later, and this repository's history will be short and squashed.

**A single ARCHITECTURE.md.** Rejected: a living document loses the reasoning
behind superseded choices, which is often the more instructive half.

## Consequences

**Accepted costs.** Overhead per decision, and a standing temptation to write
ADRs for choices too small to warrant one. The threshold: write an ADR when the
decision is costly to reverse, or when a reasonable reviewer would otherwise
assume it was never considered.

**What it buys.** The rejected options become visible. For a reader assessing
judgement rather than output, the rejected options are the more informative half.
