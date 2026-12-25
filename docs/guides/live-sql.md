# Live SQL

Ask questions about Kafka topics, and see the rows change while messages come in.

## Add a table

A table gives names and types to a topic, or to a [table of a database](connections.md). Add it once; then everybody can use it.

**Tables → Add a table**, and choose a topic. The platform reads its newest messages (JSON) and fills in the columns. Check them, then save. Flink tests the table before it is saved.

| Field | What it means |
|---|---|
| Table name | What you write after `FROM` |
| Type | For example `BIGINT`, `STRING`, `DECIMAL(18, 2)`, `ARRAY<STRING>`. The list has the usual ones; you can type any Flink type |
| Time column | When it happened. You need it to count per minute or hour |
| Wait for late messages | How long a minute stays open for messages that come late. Longer is more complete, but later |

A message that is not JSON is skipped. A field that does not fit its type is empty (`null`).

![The form to add a table](../images/add-table-light.png)

### Tables with a key

Some topics say how a thing is *now*: a newer message replaces the older one with the same key. Then choose the key columns. Such a table is always read from its start, whatever **Read from** says. Leave the key empty for events, such as orders.

## Ask

Open a worksheet, write one `SELECT`, press **Run** (or Ctrl + Enter, ⌘ + Enter on a Mac). To run only a part, select it first. Mistakes are underlined while you type.

- **Read from** says where in the topic to start: the oldest message, some time ago, or only new messages.
- Rows that change take the place of the old ones, so the list is always the answer *now*.
- Worksheets save by themselves. Only you see yours.
- **CSV** saves the rows that you see.

Orders of each 10 seconds:

```sql
SELECT window_start, COUNT(*) AS orders
FROM TABLE(TUMBLE(TABLE orders, DESCRIPTOR(order_time), INTERVAL '10' SECOND))
GROUP BY window_start, window_end
```

## When a query stops

| Reason | |
|---|---|
| You press **Stop**, or run another one from the same page | |
| 1,000 rows | Add a filter, or count instead of listing |
| You close the page | After 30 seconds, so that nobody's slot is lost |
| 5 minutes | A question that needs an answer all the time should be a [job](streaming-jobs.md): press **Save as job** |
| The server restarts | Run it again |

You can have two queries running. The rows are not kept: **Query history** shows what you ran, and opens it again.

## Where tables come from

A table is made once and then used by every worksheet and job. Press **+** next to **Tables** at the left, and choose a Kafka topic or a table of a [connected database](connections.md). `CREATE TABLE` cannot be written as SQL: the platform writes it, so that no address or password stands in a query, and everybody uses the same table.

## For the data team

- The limits are settings of the API: `DPF_QUERY_MAX_ROWS`, `DPF_QUERY_MAX_SECONDS`, `DPF_QUERIES_PER_USER`.
- Each running query uses a slot of the **live** cluster, never one of the jobs cluster. The worksheet shows how many are free. Too few? Add a worker.
- Live queries have names on Flink's page (http://localhost:8081): `live query` and the id of the query.
- A partition that is quiet for 5 seconds does not hold back time windows.
- Everybody who signs in can change every table. Roles come with milestone 4.
