# Data Platform Flink

A self-service data platform for Apache Flink: explore Kafka with live SQL, then turn a working query into a streaming or batch job. It runs on Docker, on one master machine and as many workers as you need.

> **Status: milestone 0 of 9, the foundation.** You can start a cluster on your computer, query Kafka with SQL, add workers, and lose one without losing a job. There is **no web app yet**: that starts with milestone 1. **Not tested:** real VMs and Azure. See the [roadmap](docs/roadmap.md).

![Flink's own page for the jobs cluster: three workers, one streaming job](docs/images/flink-jobs.png)

## Try it

You need Docker and about 8 GB of free memory.

```bash
make up
```

```bash
make sql
```

The table `orders` is ready, with new orders every second:

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS amount FROM orders GROUP BY city;
```

More: [run it on your computer](docs/getting-started/local.md).

## How it fits together

```mermaid
flowchart LR
  user([You]) --> gl & gj
  subgraph master[Master machine]
    gl[SQL Gateway<br/>live] --> jl[JobManager<br/>live]
    gj[SQL Gateway<br/>jobs] --> jj[JobManager<br/>jobs]
    zk[(ZooKeeper<br/>who leads, which jobs run)]
    jl --- zk
    jj --- zk
  end
  subgraph w1[Worker 1]
    tl1[TaskManager live]
    tj1[TaskManager jobs]
  end
  subgraph w2[Worker 2, 3, ...]
    tl2[TaskManager live]
    tj2[TaskManager jobs]
  end
  jl --> tl1 & tl2
  jj --> tj1 & tj2
  kafka[(Kafka)] <--> w1 & w2
  w1 & w2 --> state[(Shared storage<br/>checkpoints, savepoints)]
```

More in the [architecture overview](docs/architecture/overview.md).

## Where things are

| Folder | What it is |
|---|---|
| [`infrastructure`](infrastructure/README.md) | Flink image, master, worker, and the local cluster |
| [`tests`](tests/cluster) | tests against a running cluster |
| [`docs`](docs/index.md) | all documentation |
| [`scripts`](scripts) | the structure check that CI runs |

Every file is listed in the [codemap](docs/architecture/codemap.md). Reasons are in the [decisions](docs/adr/README.md) and the [research](docs/research/README.md).

## Security in short

Flink has no sign-in: whoever reaches its ports can run code. Locally they are open on `127.0.0.1` only. Do not run this on a server that others can reach.

---

Inspired by [Grab's posts about their Flink platform](docs/research/grab.md). Not connected to Grab, Netflix or the Apache Software Foundation. Apache Flink, Kafka, Iceberg and Polaris are trademarks of the Apache Software Foundation.
