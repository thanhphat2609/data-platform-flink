# Run it on your computer

You need **Docker** with Compose, `make`, and about 12 GB of free memory. Windows: use WSL. No Docker? Open the repository in a Codespace with 4 cores.

```bash
make up
```

The first time takes a few minutes, for the downloads. It starts a master, two workers, storage, a MySQL database with customers, and Kafka with made-up food orders, 5 every second.

| Page | |
|---|---|
| **http://localhost:8080** | **The platform.** Sign in with `admin@example.com` and `local-only-password` |
| http://localhost:8081 | Flink, **live** cluster |
| http://localhost:8082 | Flink, **jobs** cluster |

## Ask something

1. Open http://localhost:8080 and sign in.
2. **Tables → Add a table.** Choose the topic `orders`. The columns are filled in. Save.
3. **Worksheets → New worksheet.** Write this and press **Run**:

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS amount FROM orders GROUP BY city
```

The numbers change while orders come in. More: [live SQL](../guides/live-sql.md).

Next: [the demo](../guides/demo.md) goes through everything, step by step.

To try [batch jobs](../guides/batch-jobs.md), add the sample database as a [connection](../guides/connections.md): MySQL, server `mysql`, database `shop`, user `platform`, password `local-only`, certificate **Trust any**.

Prefer a terminal? `make sql` opens Flink's own SQL prompt, with the table `orders` ready. There `Q` stops a query and `quit;` leaves.

## Add a worker

```bash
make worker N=3
```

It shows up under *Task Managers* on both pages after some seconds. Nothing on the master changes.

## Break something

Start the tests. They kill a worker and a JobManager while a job runs, and check that the job goes on:

```bash
make test
```

You need [uv](https://docs.astral.sh/uv/) for this.

The other tests: `make test-api` for the API, `make test-runner` for the runner, and `make test-web` for the web app in a browser. **`make test-web` deletes the tables and worksheets of the local platform first.**

## Stop

```bash
make down
```

This deletes the local data too.

## If something is wrong

| You see | Do |
|---|---|
| `port is already allocated` | Another program uses a port from 8080 to 8085. Stop it |
| A container restarts again and again | `make status`, then `docker logs <name>`. Often there is not enough memory |
| A query shows no rows | The worksheet shows how many slots are free. Every running query uses one. Stop one, or add a worker |
