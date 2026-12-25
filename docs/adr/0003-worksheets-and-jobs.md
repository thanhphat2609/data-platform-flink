# 0003 Worksheets and jobs, no notebooks

**Status:** accepted

## Context

Notebooks work well when each cell ends and gives a result. A streaming query never ends, so a cell would run forever, and it is not clear what is running. Grab first used Zeppelin notebooks for Flink and replaced them with a SQL page ([research](../research/grab.md)).

## Decision

- A **worksheet** is for exploring: write SQL, see rows, stop.
- A **job** is what runs: saved SQL, with versions, deployed on purpose. Streaming jobs and batch jobs are different types.

## Consequences

- It is always clear what is running and which version.
- Moving from a worksheet to a job is one step in the page (milestone 2).
- No mix of text, charts and code on one page. Notebooks for exploring only are under "maybe later" in the [roadmap](../roadmap.md).
