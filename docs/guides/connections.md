# Connections

Flink can read and write the tables of a **MySQL** or **SQL Server** database directly. Nothing has to go through Kafka first. Why: [decision 0006](../adr/0006-sources.md).

## Add one

**Connections → Add a connection.** The platform tries it before it is saved.

| Field | |
|---|---|
| Server | Best is a read replica, so that jobs do not slow down the main database |
| User | A user of its own, with only the rights that jobs need: `SELECT`, and `INSERT`, `UPDATE`, `DELETE` on the tables for results |
| Certificate | **Check it** needs a certificate that Java trusts. **Trust any** still encrypts, but does not prove who the server is. Use it only inside your own network |

Then **Tables → Add a table → In a database**. Choose the table. Its columns and its key come from the database.

Use it like any other table: in worksheets, streaming jobs and [batch jobs](batch-jobs.md).

- A column whose type Flink does not know is left out, and the form says which.
- A worksheet and a batch job read such a table **once**. So does a streaming job, unless the connection [follows changes](#follow-every-change).
- A job that writes a row whose key is already there replaces that row.

## Follow every change

Set **In streaming jobs** to **Follow every change of its rows**. Then a streaming job, and an [ingestion](ingestion.md), reads all rows of a table and after that every new, changed and deleted one. It reads the change log of the database, so it adds little load. The table needs a primary key.

| Database | What it needs |
|---|---|
| MySQL | The binary log with `binlog_format=ROW` (the default), and the rights `REPLICATION SLAVE` and `REPLICATION CLIENT` for the user |
| SQL Server | CDC turned on for the database and for each table |

When a job is stopped for longer than the database keeps its change log, it cannot go on. Deploy it again with **Start without state**: it copies everything anew.

## The password

It is encrypted with `DPF_SECRET_KEY` before it is saved, and never sent to the browser. Flink gets it with each query, and hides it in its logs. Whoever loses the key must type the passwords again.

Only admins add and change connections. Editors use them.

## Not tested

**SQL Server.** The code for it is there and follows Flink's documentation, but no test has used a real server yet. MySQL is tested with each change.
