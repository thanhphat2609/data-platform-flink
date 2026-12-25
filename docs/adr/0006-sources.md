# 0006 Read databases directly, not through Kafka

**Status:** accepted. The batch part is built (milestone 3); continuous copies come with milestone 6.

## Context

Data comes from Kafka, and also from databases such as MySQL and SQL Server. One way is to send every database to Kafka first and let Flink read only Kafka. Then each source needs one more pipeline to build, watch and pay for, even for a job that runs once a day.

## Decision

Choose by what the job needs. Kafka is not a required step.

| Need | Source | Milestone |
|---|---|---|
| Events, all the time | Kafka | 1 and 2 |
| A table of a database, by schedule | Flink reads the database directly (JDBC) | 3 |
| Every change of a database, all the time | Flink reads the change log of the database (Flink CDC) | 6 |
| Changes that several teams need | One job writes them to a Kafka topic, and everybody reads the topic | 6 |

## Consequences

- A new database needs a connection, not a pipeline.
- Batch jobs read the database itself, so the platform must limit how much they read at once, and should use a read replica when there is one.
- The platform keeps passwords of databases. They must be encrypted, and never shown in SQL, logs or the browser.
- Reading the change log needs rights and settings on the database (binlog on MySQL, CDC on SQL Server).
