# The lake and ingestion

The **lake** keeps tables for a long time in shared storage, in the open format [Apache Iceberg](https://iceberg.apache.org). Every worksheet and job can read them, and so can other tools. One central catalog knows them all ([decision 0005](../adr/0005-central-iceberg-catalog.md)).

There are two ways to fill a table of the lake:

| You want | Use |
|---|---|
| A copy of a Kafka topic or of a table of a database, always up to date | **Ingestion**, on this page. No SQL to write |
| The results of a query | A [streaming job](streaming-jobs.md) or a [batch job](batch-jobs.md), with **In the lake** for its new table |

## Copy a source

1. **Ingestion → New ingestion**. Choose a table of a database, or a topic. The columns are filled in.
2. Remove columns that nobody may see, such as emails or phone numbers. They are never copied.
3. **Create**. The platform makes the table in the lake and writes the job.
4. **Deploy** it. If you are an editor, an admin [looks at it](teams.md#reviews) first.

![The copies, and one whose source has changed](../images/ingestion-light.png)

| Source | What happens |
|---|---|
| A table of a database | First all its rows are copied. Then every new, changed and deleted row follows. The table needs a primary key, and the [connection](connections.md#follow-every-change) must allow it |
| A topic, without a key | Each message becomes a row |
| A topic, with a key | A new message replaces the row of that key |

New rows are visible after the job saves its state, which is every 30 seconds. The column `_ingested_at` says when a row was read.

## When the source changes

The platform compares every source with its copy once a minute.

| In the source | What happens |
|---|---|
| A new column | The copy goes on without it, and its team gets an alert |
| A column is gone, or has another type | **The copy is paused**, with its state saved, and its team gets an alert |

Under **Ingestion**, press **Has changed**. It says what the next version makes of each change:

- a new column is added. Rows from before have no value in it;
- a column that is gone is left out. Its old values stay;
- a larger number (`INT` to `BIGINT`) makes the column in the lake larger too;
- any other type is left out, because the old and the new values do not fit in one column.

**Make a new version**, then **Deploy**. The copy goes on exactly where it was paused, so no row is lost.

If the primary key itself changes, make a new copy.

### What it cannot see

- Between the change and the next look, up to a minute passes. Rows of that minute can have empty values.
- In a topic, a field that is only missing is not a change: many messages leave out empty fields. A copy is paused when most of the newest messages have values that do not fit their column.
- Only copies are watched. A job with your own `SELECT` is not.

## Read the lake

Tables of the lake are under **Tables** like all others.

| Where | What it reads |
|---|---|
| A worksheet, a batch job | The table as it is now. The query ends when all rows are there |
| A streaming job, a table without a key | The rows now, and then each new one |
| A streaming job, a table with a key | The table once, at the start: Flink cannot follow rows that are replaced |

The columns of such a table cannot be changed by hand. **Deleting it deletes its rows too.**

## For the data team

- The catalog is Apache Polaris, on the master, port 8181. Its data is in the platform's Postgres, so the [backup](operations.md#backups) has it. Other tools sign in as `platform` with `LAKE_SECRET`, in the catalog `lake`, and find the tables under `data`.
- `LAKE_SECRET` can read and change every table of the lake. It is for you, not for users.
- Jobs hold the key of the storage. Python code of users can read it: another reason for reviews.
- `DPF_CHECK_SOURCES_EVERY_SECONDS` (60) says how often sources are compared.
- A new version of a job names its columns, so an older version still runs after a column was added.
- Many small files and old versions pile up. Looking after them is milestone 7.
- For Azure, set `LAKE_LOCATION` to `abfss://…`, `LAKE_STORAGE` and `LAKE_FILES` to Azure's settings, and the three `AZURE_…` settings. **Not tested yet** (milestone 9).
