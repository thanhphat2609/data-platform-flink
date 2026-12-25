# 0002 Separate clusters for live queries and jobs

**Status:** accepted

## Context

Tasks on one TaskManager share its memory. A user's heavy query can crash it, and every job on it restarts. The two uses also want opposite settings: a job must save its state often, but with that on, a live query shows rows only after each save. We saw this in the first test: a query for 20 rows waited and showed nothing.

## Decision

Two Flink clusters on the same machines: `live` for queries, without checkpoints, and `jobs` for streaming and batch jobs, with checkpoints. Each has its own JobManager, SQL Gateway, and a TaskManager on every worker.

## Consequences

- A query cannot take slots or memory from a job. CPU is limited for each TaskManager.
- More memory is needed: two JobManagers, two gateways, and two TaskManagers on each worker.
- Jobs still share one cluster with each other. A bad job can disturb others; a cluster for each job can come later if that hurts. PyFlink gets its own cluster in milestone 5.
