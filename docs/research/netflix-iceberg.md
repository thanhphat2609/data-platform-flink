# Netflix and Iceberg

> **How sure is this?** Netflix's own posts could not be opened from where this was written. This page comes from search extracts and from articles by others. Read the originals before milestone 6.

## What they do

- **One central catalog.** Netflix wrote its own Iceberg catalog, called Polaris, to replace the Hive Metastore. Every engine asks it. It seems to be a different program from **Apache Polaris**, which has the same name.
- **Services look after the tables, not the users.** Each write sends an event. The services decide from these events what a table needs.
  - *Autotune* merges small files.
  - *AutoOptimize* follows three rules: do it just in time, only if it is worth it, and rewrite as little as possible.
  - *Janitors* find old versions and files that no table uses. A separate service deletes them and writes down what it deleted.
- **Ingestion only adds rows** to Iceberg tables. When a source changes in a way that breaks the table, the pipeline pauses and its owner is told.
- **Streaming SQL** has a mode to look at rows while writing, and checks the SQL while you type.

## Sources

- [Optimizing data warehouse storage](https://netflixtechblog.com/optimizing-data-warehouse-storage-7b94a48fdcbe) (Netflix)
- [Data Mesh](https://netflixtechblog.com/data-mesh-a-data-movement-and-processing-platform-netflix-1288bcab2873) (Netflix)
- [Streaming SQL in Data Mesh](https://netflixtechblog.com/streaming-sql-in-data-mesh-0d83f5a00d08) (Netflix)
- [How Netflix operates Iceberg](https://blog.det.life/i-spent-4-hours-learning-how-netflix-operates-apache-iceberg-at-scale-c93a9f94c539) (an article by someone else)

## What we take

| Idea | Milestone |
|---|---|
| Errors while typing | 1 |
| One central catalog ([decision 0005](../adr/0005-central-iceberg-catalog.md), proposed) | 6 |
| A breaking change pauses ingestion and tells the owner | 6, then removed: [decision 0008](../adr/0008-no-ingestion-feature.md) |
| Merge files only when a table needs it | 7 |
| Finding old files and deleting them are two steps, with a record | 7 |

Iceberg's own Flink library can already merge files, remove old versions and find unused files. We use that, and add the part that decides when: [what we tried](lake-maintenance.md).
