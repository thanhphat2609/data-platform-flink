# Batch jobs

A batch job does its work and is over: the totals of yesterday, or a copy of a table each night. It has **tasks**, which run in order, and a schedule.

## Make one

**Batch jobs → New batch job.**

1. Say when it **starts**: by a schedule, after another job, or only by hand. Below the schedule you see its next three times.
2. Write the SQL of the first task, one `SELECT`, and choose the table for its results.
3. **Add a task** for the next step. Under **Starts after**, choose the tasks that it waits for. Tasks that do not wait for each other run at the same time.
4. **Save.** Flink checks every task first.

![The form of a batch job with four tasks](../images/batch-edit-light.png)

## Rows that are there already

When a task writes into a table of the lake, choose what happens to the rows that are in it:

| | |
|---|---|
| **Keep them** | The results are added. If the table has a key, a row with the same key is replaced |
| **Replace the whole table** | Only the new results are in it afterwards. Use it for a full copy, such as `SELECT * FROM customers`: rows that were deleted in the source go, too |

Readers see the old rows until the task has succeeded, then the new ones. If it fails, the old ones stay.

- If the query gives **no rows at all**, the old rows stay.
- Only one task can fill a table that is replaced. The platform refuses a second job for it, because one would delete the rows of the other.
- Do not use `{{ start }}` and `{{ end }}` with it, unless only that period should be in the table.

## The period of a run

A run is about a time, not about "now". The daily run of 6:00 is about the time from 6:00 yesterday to 6:00 today. Write it in the SQL like this:

| You write | You get |
|---|---|
| `{{ start }}`, `{{ end }}` | The start and the end of the period, in the time zone of the job |
| `{{ day }}` | The day on which the period starts |

```sql
SELECT {{ day }}, c.tier, COUNT(*), SUM(o.amount)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_time >= {{ start }} AND o.order_time < {{ end }}
GROUP BY c.tier
```

So the same run can be done again later with the same result. Two things help with that:

- Always filter with `{{ start }}` and `{{ end }}`.
- Write into a table with a **key**, or replace the whole table. Otherwise a second run adds the same rows again.

A job that starts after another one gets the period of that job. A job without any schedule gets yesterday.

## Run it, and look

**Run now** starts it for the last period. **Past days** starts one run for each period in those days, one after another, at most 100. Use it for a new job that needs older data.

![One run, with its four tasks](../images/batch-run-light.png)

| What happens | |
|---|---|
| A task fails | It is tried again (2 times, 1 minute apart, unless you change that). Then the run fails, and the tasks after it are skipped |
| You repaired the SQL | A run keeps the version it started with. Press **Run now** for a new run |
| The database was away | **Go on from here** does only the tasks that did not succeed |
| A run takes longer than its schedule | The next one waits. A job never runs twice at the same time |
| The platform was off | When it is back, only the newest missed period runs. For the others use **Past days** |

## Data that a task can read

- **Kafka topics**, from the oldest message that is still there to the newest one at the start of the task. Kafka deletes old messages, so past days work only as far back as it keeps them.
- **[Python functions](python.md)** work in the SQL of a task.
- **Tables of MySQL and SQL Server**: see [Connections](connections.md).
- Not Kafka tables with a key: Flink cannot read those in a batch job.

Results go to a table of [the lake](lake.md) or of a database, or to a Kafka topic. The platform does not create tables in databases: ask who looks after the database.

## For the data team

- Batch tasks run on the **jobs** cluster, at most `DPF_BATCH_TASKS_AT_ONCE` (4) at the same time in the whole platform, so that slots are left for streaming jobs. A task waits when no slot is free.
- On Flink's page a task has the name of the job, then its own name.
- Everything about runs is in Postgres. When the API restarts, it finds the running tasks again and goes on.
- A run that fails sends an [alert](operations.md#alerts).
