# The lake

The **lake** keeps tables for a long time in shared storage, in the open format [Apache Iceberg](https://iceberg.apache.org). Every worksheet and job can read them, and so can other tools. One central catalog knows them all ([decision 0005](../adr/0005-central-iceberg-catalog.md)).

Any job can fill a table of the lake. Write one `SELECT`, and under **Write the results to** choose **New table for these results**, then **In the lake**. The platform makes the table from the columns of your query.

## Copy a table or a topic

A copy is a job like any other: `SELECT * FROM customers`. Leave out columns that nobody may see, such as emails, by naming only the others. First add the source under **Tables**.

| You want | Use |
|---|---|
| A copy by schedule | A [batch job](batch-jobs.md#rows-that-are-there-already). Choose **Replace the whole table**, so that rows that are gone in the source are gone in the copy |
| A copy that is always up to date | A [streaming job](streaming-jobs.md). For a table of a database, its [connection](connections.md#follow-every-change) must follow every change, and both tables need the same key |
| Every message of a topic, for longer than Kafka keeps it | A streaming job |

New rows of a streaming job are visible after it saves its state, which is every 30 seconds.

**When a column of the source changes**, nothing tells you before the job fails or its values are empty. Correct the table of the source under **Tables**, and the SQL of the job. The columns of a table in the lake cannot be changed: for a new column, make a new table.

## Read the lake

Tables of the lake are under **Tables** like all others.

| Where | What it reads |
|---|---|
| A worksheet, a batch job | The table as it is now. The query ends when all rows are there |
| A streaming job, a table without a key | The rows now, and then each new one |
| A streaming job, a table with a key | The table once, at the start: Flink cannot follow rows that are replaced |

A streaming job also does not see it when a batch job **replaces the whole table**: it keeps the old rows. Read such a table with a batch job.

A streaming job that reads the lake must not be stopped for more than two days. What it has not read by then is in versions that are gone, and it must start again from the beginning of the table.

The columns of such a table cannot be changed by hand. **Deleting it deletes its rows too.**

## Its files are looked after

A job adds small files at every save, twice a minute. Many small files make queries slow. So the platform measures each table every five minutes, and does something only when it pays off:

| Work | When | What happens |
|---|---|---|
| Merge files | 50 new files since the last time, and they are small, or a tenth of the rows were replaced | Few large files are written, without the replaced rows |
| Remove old versions | Once a day, when there are versions older than 48 hours | They go, with the files that only they need |
| Delete lost files | Once a day, when old versions were removed | Files that no version knows go when they are older than 72 hours |

**Operate → Lake** shows all tables. Press a table to see what was done, and what it brought. Its team can also start each work there at once.

![The files of a table: three kinds of work, and what was done](../images/lake-light.png)

Jobs and queries go on meanwhile. If the work fails, the table stays as it was, its team gets an alert, and the platform tries again after 6 hours.

## For the data team

- The catalog is Apache Polaris, on the master, port 8181. Its data is in the platform's Postgres, so the [backup](operations.md#backups) has it. Other tools sign in as `platform` with `LAKE_SECRET`, in the catalog `lake`, and find the tables under `data`.
- `LAKE_SECRET` can read and change every table of the lake. It is for you, not for users.
- Jobs hold the key of the storage. Python code of users can read it: another reason for reviews.
- The platform [looks after the files](#its-files-are-looked-after) by itself.
- For Azure, set `LAKE_LOCATION` to `abfss://…`, `LAKE_STORAGE` and `LAKE_FILES` to Azure's settings, and the three `AZURE_…` settings. **Not tested yet** (milestone 9).
- Looking after files runs as short jobs on the **Python** cluster, one at a time, so it takes no slot from the SQL jobs. One round merges at most 10 GB; the rest follows in the next one.
- Its settings are of the API: `DPF_LOOK_AFTER_LAKE_EVERY_SECONDS` (300), `DPF_LAKE_MERGE_AFTER_FILES` (50), `DPF_LAKE_KEEP_HOURS` (48), `DPF_LAKE_UNUSED_HOURS` (72).
- **A backup older than `DPF_LAKE_KEEP_HOURS` cannot bring the lake back**: its files are deleted. Never set it lower than the time between two backups, and `DPF_LAKE_UNUSED_HOURS` never lower than it.
