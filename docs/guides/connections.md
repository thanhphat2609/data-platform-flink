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
- A streaming job or a worksheet reads such a table **once**, at its start. Following every change comes with milestone 6.
- A job that writes a row whose key is already there replaces that row.

## The password

It is encrypted with `DPF_SECRET_KEY` before it is saved, and never sent to the browser. Flink gets it with each query, and hides it in its logs. Whoever loses the key must type the passwords again.

Everybody who signs in can add tables of a connection. Roles come with milestone 4.

## Not tested

**SQL Server.** The code for it is there and follows Flink's documentation, but no test has used a real server yet. MySQL is tested with each change.
