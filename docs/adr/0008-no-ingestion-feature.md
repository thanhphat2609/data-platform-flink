# 0008 No separate feature for ingestion

**Status:** accepted, and built. It takes back a part of milestone 6.

## Context

Milestone 6 had a page **Ingestion**: a short form that copied a topic or a table into the lake. The platform wrote the job, compared the source with its copy every minute, and paused the copy when a column was gone.

Behind it was a normal streaming job. So there were three places to make a job, and people had to learn which one to use. A copy is also only `SELECT * FROM customers`, which a streaming or a batch job can do.

## Decision

There are two kinds of jobs, streaming and batch. A copy is one of them. The page, its API and the watching of sources are removed.

One thing was missing for a full copy by schedule: rows that were deleted in the source stayed in the copy. So a batch task can now **replace the whole table**.

## Consequences

- One way to do each thing, and less code to look after.
- People choose the columns, and make the table for the results from the query.
- **Nobody watches the columns of a source any more.** When one is gone or has another type, the job fails or writes empty values, and its owner corrects the table and the SQL.
- A table of the lake cannot get a new column. If this is needed often, it belongs to the page **Tables**, not to a new feature.
- Jobs and tables that were made on the old page stay, as normal ones.
