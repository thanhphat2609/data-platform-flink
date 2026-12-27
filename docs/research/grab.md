# Grab

Read in full, from the public repository of [Grab's engineering blog](https://github.com/grab/engineering-blog).

## What they built

| Year | Post | Main points |
|---|---|---|
| 2023 | [An elegant platform](https://engineering.grab.com/an-elegant-platform) | One web page for Kafka, Flink and more. Changes become merge requests with approval |
| 2023 | [Safer Flink deployments](https://engineering.grab.com/safer-flink-deployments) | Savepoint, stop, deploy, health check; go back if it fails |
| 2024 | [Zeppelin for data exploration](https://engineering.grab.com/rethinking-streaming-processing-data-exploration) | Notebooks to query Kafka |
| 2025 | [The journey on FlinkSQL](https://engineering.grab.com/the-complete-stream-processing-journey-on-flinksql) | Zeppelin replaced by a SQL page on the SQL Gateway |
| 2025 | [Predictive autoscaling](https://engineering.grab.com/ml-predictive-autoscaling-for-flink) | Machine learning sets the CPU; more than 35% saved |
| 2026 | [Shadow testing](https://engineering.grab.com/enhancing-flink-shadow-testing) | A new version runs beside the old one, before release |
| 2026 | [One-click ingestion](https://engineering.grab.com/one-click-data-ingestion-platform-with-apache-flink) | Kafka and MySQL changes into tables, in minutes |
| 2026 | [Move to Iceberg](https://engineering.grab.com/our-journey-to-apache-iceberg-adoption) | Iceberg in place of Hive tables, the most valuable tables first. One query went from 70 seconds to 6 |

**Live SQL:** page → their control service → SQL Gateway → a shared Flink cluster. Kafka topics appear as tables, from a central catalog (Hive Metastore). The first result comes in about 1 minute; with Zeppelin it was about 5.

**Why they left Zeppelin:** it stayed behind on Flink versions, started slowly (about 5 minutes), and was hard to connect to other tools.

**SQL jobs:** the user fills in a form with the SQL. The job runs in a program that Grab looks after. About 10 minutes to production.

## What their posts do not mention

Schedules, batch jobs on Flink, the Flink Kubernetes Operator, and PyFlink. For those we make our own choices.

## What we take

| Idea | Milestone |
|---|---|
| SQL page on the SQL Gateway; tables ready to use | 1 |
| From a query to a job through a form; savepoint, deploy, check, go back | 2 |
| Approval before production | 4 |
| Ingestion into tables with a few clicks | 6, then removed: [decision 0008](../adr/0008-no-ingestion-feature.md) |
| Shadow testing; advice on size (simple rules, no machine learning) | 8 |

Different here: Docker in place of their own setup, batch jobs with schedules, and PyFlink.
