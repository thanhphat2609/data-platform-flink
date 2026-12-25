# Streaming jobs

A job is a query that always runs. It reads from Kafka, from databases or from the [lake](ingestion.md), and writes its results into a table.

## Make one

1. Try the query in a [worksheet](live-sql.md) until the rows are right. Press **Save as job**.
2. **Write the results to**: choose a table, or **New table for these results**. The platform takes the columns from your query and makes the table: **in the lake**, where all rows are kept, or **in Kafka**, where programs get each row at once.
3. **Save job**. Flink checks it first. Nothing runs yet. If you are an editor, an admin [looks at it](teams.md#reviews) next.
4. **Deploy**.

| Field | What it means |
|---|---|
| Key (of a new table) | Rows of a query with `GROUP BY` change later. The key says which row it is, usually the columns after `GROUP BY` |
| Parallelism | How many slots the job uses. Start with 1. Use more when it cannot keep up |
| Forget a key not seen for | The job remembers something for each key. Without a limit this grows for ever when keys are always new, such as order numbers |

Where SQL is not enough, call a [Python function](python.md), or write the whole job in Python.

## Change it

**Edit** makes a new version. The old ones stay. **Deploy** then:

1. saves the state of the running version, and stops it,
2. starts the new one from that state, so counts and sums go on,
3. checks that it is healthy,
4. **goes back to the old version by itself** if it is not.

The results stop for some seconds meanwhile.

Not every change can go on from the old state. Flink cannot fit it when you group by something else, or count another thing. Then you see *The saved state does not fit the new SQL*, and the old version runs on. Deploy again and choose **Start without state**: counts start from zero, and you choose where in the topic to begin.

![The dialog to deploy a version](../images/deploy-light.png)

## Go back by hand

Under **Versions**, open an old one and press **Deploy version**. In the dialog you can also choose an older saved state. Then the job reads again everything after that moment.

## How it is doing

| Status | |
|---|---|
| Starting, Stopping | Some seconds. Its state is being read or saved |
| Running | All tasks run |
| Restarting | It failed and Flink tries again by itself. The reason is next to it |
| Failed | Flink gave up, or a new version was not healthy. Look at **Log** |
| Stopped | Its state is saved. **Deploy** goes on from there |

A lost worker needs nothing from you: the job goes on from its last saved state on another one.

## For the data team

- Settings of the API: `DPF_DEPLOY_MAX_SECONDS` (120), `DPF_TOPIC_PARTITIONS` (4), `DPF_TOPIC_REPLICATION` (1; use 3 on a real Kafka).
- In Kafka's tools the job's reading position is under the group `data-platform-flink-` and the id of the job.
- After a crash, a result can reach Kafka twice. In a table with a key this does no harm. In the lake no row counts twice.
- Rows in the lake are visible after each saved state, every `CHECKPOINT_INTERVAL`.
- A Kafka partition that is quiet for 60 seconds does not hold back time windows.
- Charts, alerts and old saved state: [Operations](operations.md).
