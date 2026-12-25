# 0005 One central Iceberg catalog

**Status:** proposed. To be decided in milestone 6.

## Context

Iceberg tables need a catalog: the place that knows which tables exist and which version is current. If each job has its own, tools disagree and nobody can look after the tables. Netflix runs one central catalog, and separate services that look after the tables ([research](../research/netflix-iceberg.md)).

## Decision (proposed)

One catalog for every engine, behind Iceberg's standard REST interface: **Apache Polaris**, with its data in Postgres on the master. Looking after tables (merging small files, removing old versions) is a separate job of this platform, in milestone 7.

## Consequences

- Flink, and later other engines, see the same tables and the same permissions.
- One more service on the master to run and to back up.
- Polaris stores the rules for maintenance but does not do the work.
- Because the interface is a standard, the catalog behind it can be changed.
