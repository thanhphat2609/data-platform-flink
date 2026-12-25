# Architecture

One **master** machine decides. **Workers** do the work. To get more power, add a worker.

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

The browser talks to the web app only. The API is the one part that talks to Flink, and it decides which SQL may run.

## How a live query runs

1. The API checks that the text is one `SELECT`, and finds the saved tables that it names.
2. It opens a session on the live SQL Gateway, creates those tables in it, and starts the query.
3. It reads the changes that Flink sends (a new row, a changed row, a deleted row) and keeps the rows as they are now.
4. The browser asks every second: is there something new?
5. The query stops when you stop it, when its page is closed, at 1,000 rows, or after 5 minutes. Then the session is closed and the slot is free.

A user never writes `CREATE TABLE`. The API writes it from the saved table, so nobody can point a table at another server or see its settings.

## Three clusters

Each machine runs parts of three separate Flink clusters:

| Cluster | For | Saves state |
|---|---|---|
| **live** | short queries, while a person looks at the rows | no |
| **jobs** | streaming and batch jobs | every 30 seconds |
| **python** | jobs with Python in them | every 30 seconds |

A heavy live query cannot take the slots or the memory of a job. They share the machine's CPU; each TaskManager has a limit. Why: [decision 0002](../adr/0002-separate-live-and-jobs-clusters.md) and [decision 0007](../adr/0007-python-on-its-own-cluster.md).

The live cluster does not save state on purpose. When a cluster does, Flink shows rows only after each save, so a query would seem to hang.

## How a batch job runs

The API looks every few seconds at the runs that are not over. It starts each task whose earlier tasks have succeeded, asks Flink how the running ones are doing, and tries failed ones again. What it knows is in Postgres only, so after a restart it goes on where it was.

## How the lake works

A table of the lake is made of files in shared storage. The catalog says which files belong to its newest version. A job writes new files all the time, and tells the catalog about them when it has saved its state: then all of them count at once. So a reader never sees half of a write, and after a crash no row counts twice.

The API also [looks after these files](../guides/ingestion.md#its-files-are-looked-after). It decides from the numbers in the catalog, and the runner starts a short job on the Python cluster. A slot is taken only while there is work.

An [ingestion](../guides/ingestion.md) is a streaming job that the platform writes itself. The API remembers what the source looked like, compares it every minute, and pauses the job when a column is gone or has another type.

## How Python runs

The cluster **python** has no SQL Gateway. The API sends the code to the *runner*, a container that starts a new process with PyFlink for each piece of work, for at most a minute. That process checks the code, or starts the job. A job takes the code of its functions with it to the workers, where Python runs in processes beside Flink. More: [the guide](../guides/python.md#for-the-data-team).

## How a job is deployed

```mermaid
flowchart LR
  save[Save the state<br/>and stop the old version] --> start[Start the new version<br/>from that state] --> ok{Healthy?}
  ok -- yes --> run[It runs]
  ok -- no --> back[Start the old version<br/>from the same state]
```

*Healthy* means: every task runs, nothing has failed, and the job has saved its state once. The last one also proves that it can write its results. If the state of the old version cannot be saved, nothing is changed and it runs on.

The API looks at both clusters with jobs every 5 seconds and writes down how each job is doing. The name of a job in Flink holds the id of its deployment, so the API finds its jobs again after a restart.

## How a version is tested

The API reads where each topic ends now. Then it lets the new version and the old one compute the same part of the input, one after the other. In both, the table for the results is replaced by a new topic with the same columns and the same key. The API reads both topics, compares the rows, and deletes the topics.

The end is a place in each partition and not a time, because a message can arrive later than its time says. With a time, even two equal versions gave different results.

To try the saved state, the API asks the running job for a copy, and starts the new version from it until it is healthy. This too writes into the topic of the test. The name of each job in Flink holds the id of the test, so after a restart the API finds and stops what is left. For tables of the lake the state is not tried: it knows files that are not in the table yet, and they must not get into another one.

## Who may do what

The API knows three roles (viewer, editor, admin), and each table and job belongs to a team. The web app hides what a person may not do, but the check is in the API: a test asks every route with every role. What an editor saves waits for an admin before it can run. More: [people, teams and reviews](../guides/teams.md).

## What the API does by itself

| Every | Work |
|---|---|
| 5 seconds | Compares its list of jobs with the cluster; starts and watches batch runs; sends new alerts; cleans up after tests that were cut off |
| minute | Takes the numbers of each running job, for the charts; compares the sources of ingestions with their copies |
| 5 minutes | Measures the files of the lake, and asks for work on them where it pays off |
| hour | Deletes saved state that nobody goes back to |

## What happens when something breaks

| Lost | What happens | Tested |
|---|---|---|
| A worker | After 20 seconds the master notices. The job continues on another worker from its last checkpoint | yes |
| The JobManager | It starts again, reads the running jobs from ZooKeeper, and continues them | yes |
| The master machine | Jobs stop until it is back. Their state is safe in shared storage; the list of running jobs is on the master's disk. People, tables and jobs come back from the [backup](../guides/operations.md#backups) | only the backup |
| The API | Jobs run on. Live queries stop, and their rows are gone. The rest is in Postgres | partly |
| The catalog | Jobs that write to the lake fail to save, and try again until it is back | no |
| Shared storage | Jobs cannot save state, and fail if it stays away | no |

"Continues" means at most the work since the last checkpoint is done again. The other workers need enough free slots for the job.

## How a worker joins

A worker knows two things: its own name and the master's address. Its TaskManagers ask ZooKeeper on the master who leads, and register there. The master needs no list of workers and no restart.

More: [infrastructure](../infrastructure/overview.md), [codemap](codemap.md), [decisions](../adr/README.md).
