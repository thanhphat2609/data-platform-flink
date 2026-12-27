# Data Platform Flink

A self-service data platform for Apache Flink: explore Kafka with live SQL, turn a working query into a streaming or batch job, and keep the results in Iceberg tables. It runs on Docker, on one master machine and as many workers as you need.

> **Status: milestone 9 of 9, real machines on Azure.** You can explore Kafka topics and database tables with SQL in the browser, copy them into Iceberg tables that stay up to date, turn a query into a job that always runs, build scheduled jobs with several tasks, add Python where SQL is not enough, and work in teams, with reviews, alerts and charts. The whole demo ran on three Azure VMs. **Not tested:** SQL Server, and a third worker on real VMs. See the [roadmap](docs/roadmap.md).

**▶ [Watch the demo on YouTube](https://youtu.be/VkEmBtmvldc)** (10 minutes): every feature, step by step, on three Azure VMs.

<a href="https://youtu.be/VkEmBtmvldc">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/worksheet-dark.png">
  <img alt="A worksheet: tables at the left, SQL at the right, and below it four rows that change while orders come in" src="docs/images/worksheet-light.png">
</picture>
</a>

## Try it

You need Docker and about 13 GB of free memory.

```bash
make up
```

Open http://localhost:8080 and sign in with `admin@example.com` and `local-only-password`. Under **Tables**, add a table from the topic `orders`, which gets new orders every second. Then ask in a worksheet:

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS amount FROM orders GROUP BY city
```

**New here? [The demo](docs/guides/demo.md) goes through everything, step by step.**

More: [run it on your computer](docs/getting-started/local.md), [run it on Azure](docs/getting-started/azure.md), [live SQL](docs/guides/live-sql.md), [streaming jobs](docs/guides/streaming-jobs.md), [batch jobs](docs/guides/batch-jobs.md), [the lake](docs/guides/lake.md), [Python](docs/guides/python.md), [people and reviews](docs/guides/teams.md), [operations](docs/guides/operations.md).

## How it fits together

```mermaid
flowchart LR
  user([You]) --> web
  api -. alerts .-> chat([Your chat])
  subgraph master[Master machine]
    web[Web app] --> api[API]
    api --- db[(Postgres<br/>people, tables, jobs, runs)] --> backup[Daily backup]
    api --> gl[SQL Gateway<br/>live] --> jl[JobManager<br/>live]
    api --> gj[SQL Gateway<br/>jobs] --> jj[JobManager<br/>jobs]
    api --> rp[Runner<br/>python] --> jp[JobManager<br/>python]
    api --> cat[Catalog<br/>tables of the lake] --- db
    zk[(ZooKeeper<br/>who leads, which jobs run)]
    jl --- zk
    jj --- zk
    jp --- zk
  end
  subgraph w1[Worker 1]
    tl1[TaskManager live]
    tj1[TaskManager jobs]
    tp1[TaskManager python]
  end
  subgraph w2[Worker 2, 3, ...]
    tl2[TaskManager live]
    tj2[TaskManager jobs]
    tp2[TaskManager python]
  end
  jl --> tl1 & tl2
  jj --> tj1 & tj2
  jp --> tp1 & tp2
  kafka[(Kafka)] <--> w1 & w2
  sql[(MySQL, SQL Server)] <--> w1 & w2
  w1 & w2 --> state[(Shared storage<br/>checkpoints, savepoints)]
  w1 & w2 <--> lake[(The lake<br/>Iceberg tables)]
  w1 & w2 -. which version is current .-> cat
```

More in the [architecture overview](docs/architecture/overview.md).

## Where things are

| Folder | What it is |
|---|---|
| [`apps/web`](apps/web) | the web app: React and TypeScript |
| [`apps/api`](apps/api) | the API: Python, FastAPI, Postgres |
| [`apps/runner`](apps/runner) | checks and starts jobs with Python in them |
| [`infrastructure`](infrastructure/README.md) | Flink image, master, worker, the local cluster, and real machines |
| [`tests`](tests/cluster) | tests that break the running cluster |
| [`docs`](docs/index.md) | all documentation |
| [`scripts`](scripts) | checks that CI runs |

## Jobs

A streaming job always runs. Each change is a new version, and a bad one is taken back by itself.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/job-dark.png">
  <img alt="The page of a job: it runs, its versions are at the left and the SQL at the right" src="docs/images/job-light.png">
</picture>

Before you deploy a change, test it: both versions read the same messages, and you see which rows would be different.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/test-dark.png">
  <img alt="A test of a version: rows that have changed, with the old and the new values" src="docs/images/test-light.png">
</picture>

A batch job runs its tasks in order, by a schedule or after another job.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/batch-run-dark.png">
  <img alt="A run of a batch job: a graph of four tasks that succeeded, and the SQL and log of one of them" src="docs/images/batch-run-light.png">
</picture>

Keep results, and copies of topics and database tables, in the lake: open Iceberg tables in shared storage. Their files are merged and cleaned by themselves.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/lake-dark.png">
  <img alt="The files of a table in the lake: three kinds of work, and what was done" src="docs/images/lake-light.png">
</picture>

Where SQL is not enough, write a Python function, try it, and call it in any job.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/function-dark.png">
  <img alt="A Python function in an editor, and below it three calls with their results" src="docs/images/function-light.png">
</picture>

## For the data team

Roles and teams, a review before a job of another team runs, an audit log, alerts to your chat, charts of each job, daily backups.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/metrics-dark.png">
  <img alt="Charts of a running job: rows per second, messages that wait, and how busy it is" src="docs/images/metrics-light.png">
</picture>

Every file is listed in the [codemap](docs/architecture/codemap.md). Reasons are in the [decisions](docs/adr/README.md) and the [research](docs/research/README.md).

## Security in short

The web app has a sign-in with roles, and people write a `SELECT` only: the platform writes every other statement. Python is different: it runs as it is written, so [let an admin review it](docs/guides/python.md#for-the-data-team). Flink itself has no sign-in: whoever reaches its ports can run code. Locally every port is open on `127.0.0.1` only. Do not run this on a server that others can reach.

---

Inspired by [Grab's posts about their Flink platform](docs/research/grab.md). Not connected to Grab, Netflix or the Apache Software Foundation. Apache Flink, Kafka, Iceberg and Polaris are trademarks of the Apache Software Foundation.
