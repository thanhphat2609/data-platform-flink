# Architecture

One **master** machine decides. **Workers** do the work. To get more power, add a worker.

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

The web app, its API and its database join the master in milestone 1. Until then you use the SQL prompt (`make sql`) and Flink's own pages.

## Two clusters

Each machine runs parts of two separate Flink clusters:

| Cluster | For | Saves state |
|---|---|---|
| **live** | short queries, while a person looks at the rows | no |
| **jobs** | streaming and batch jobs | every 30 seconds |

A heavy live query cannot take the slots or the memory of a job. The two share the machine's CPU; each TaskManager has a limit. Why: [decision 0002](../adr/0002-separate-live-and-jobs-clusters.md).

The live cluster does not save state on purpose. When a cluster does, Flink shows rows only after each save, so a query would seem to hang.

## What happens when something breaks

| Lost | What happens | Tested |
|---|---|---|
| A worker | After 20 seconds the master notices. The job continues on another worker from its last checkpoint | yes |
| The JobManager | It starts again, reads the running jobs from ZooKeeper, and continues them | yes |
| The master machine | Jobs stop until it is back. Their state is safe in shared storage; the list of running jobs is on the master's disk | no |
| Shared storage | Jobs cannot save state, and fail if it stays away | no |

"Continues" means at most the work since the last checkpoint is done again. The other workers need enough free slots for the job.

## How a worker joins

A worker knows two things: its own name and the master's address. Its TaskManagers ask ZooKeeper on the master who leads, and register there. The master needs no list of workers and no restart.

More: [infrastructure](../infrastructure/overview.md), [codemap](codemap.md), [decisions](../adr/README.md).
