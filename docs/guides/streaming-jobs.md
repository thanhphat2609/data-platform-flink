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

## Test it first

Under **Versions**, press **Test version**. The new version and the one that runs then read the same messages, and you see which rows would be different. The job itself runs on, and **nothing is written into its table**.

1. Choose from when to read messages. A shorter time is faster. Take one that is longer than the time windows in your query.
2. Under **Tests**, wait for the result. It takes some seconds to some minutes.

![A test: some rows have changed, and the old and new values are next to each other](../images/test-light.png)

| Result | What it means |
|---|---|
| The same results as version 1 | You changed only how it is computed, not what |
| 4 changed, 1 missing, 2 new | Look at the examples. Did you want this? |
| It goes on from the saved state | A copy of the saved state was tried. A deploy keeps your counts |
| It does not go on from the saved state | You will have to deploy it without state |

You can test a version before an admin has approved it. The result is shown in the review, and when you deploy.

Good to know:

- Values that are always new, such as `CURRENT_TIMESTAMP`, are always different. Only `_ingested_at` is left out.
- The last digits of numbers such as `DOUBLE` are not compared: a sum depends a little on the order of the rows.
- Without a key in the table for the results, a changed row counts as one missing and one new row.
- Topics with a key, and tables of the lake, are read as a whole. So are tables of a database. If somebody changes those during the test, a few rows can differ for this reason only.
- The saved state is tried only when the job writes to Kafka. Else a deploy finds out, and goes back by itself.
- A job that reads its own results cannot be tested.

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

Under **Metrics** there is advice about its size: too small, too large, or right. **New version with …** opens the form with a better parallelism. More than the number of partitions of a topic does not make reading faster.

A lost worker needs nothing from you: the job goes on from its last saved state on another one.

## For the data team

- Settings of the API: `DPF_DEPLOY_MAX_SECONDS` (120), `DPF_TOPIC_PARTITIONS` (4), `DPF_TOPIC_REPLICATION` (1; use 3 on a real Kafka).
- A test runs on the same cluster as the job, and needs as many free slots as the version has parallelism. Keep some slots free: a job that has to start again needs its own back. It computes one version after the other, each for at most `DPF_TRIAL_MAX_SECONDS` (600) and `DPF_TRIAL_MAX_ROWS` (200,000). It writes into topics named `data-platform-flink-test-…`, and deletes them at the end.
- In Kafka's tools the job's reading position is under the group `data-platform-flink-` and the id of the job.
- After a crash, a result can reach Kafka twice. In a table with a key this does no harm. In the lake no row counts twice.
- Rows in the lake are visible after each saved state, every `CHECKPOINT_INTERVAL`.
- A Kafka partition that is quiet for 60 seconds does not hold back time windows.
- Charts, alerts and old saved state: [Operations](operations.md).
