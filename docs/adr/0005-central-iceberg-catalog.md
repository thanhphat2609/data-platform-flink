# 0005 One central Iceberg catalog

**Status:** accepted, built in milestone 6.

## Context

Iceberg tables need a catalog: the place that knows which tables exist and which version is current. If each job has its own, tools disagree and nobody can look after the tables. Netflix runs one central catalog, and separate services that look after the tables ([research](../research/netflix-iceberg.md)).

## Decision

One catalog for every engine, behind Iceberg's standard REST interface: **Apache Polaris**, on the master, with its data in the platform's own Postgres. The API is the only part that creates, changes and drops tables in it. Jobs only add rows. Looking after tables (merging small files, removing old versions) is a separate job of this platform, in milestone 7.

The files are in shared storage. Which one is a setting: a stand-in for S3 on your own computer, Azure Data Lake Storage on real machines.

## Consequences

- Flink, and later other engines, see the same tables.
- One more service on the master to run. Its data is in the same backup as everything else.
- While the catalog is away, jobs cannot save new rows in the lake, and try again. Kafka jobs do not notice.
- Flink and the API share one user of the catalog. Who may do what is decided by the platform's own roles, not by Polaris.
- Polaris stores the rules for maintenance but does not do the work.
- Because the interface is a standard, the catalog behind it can be changed.
