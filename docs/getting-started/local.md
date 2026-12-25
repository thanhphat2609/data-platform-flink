# Run it on your computer

You need **Docker** with Compose, `make`, and about 8 GB of free memory. Windows: use WSL. No Docker? Open the repository in a Codespace with 4 cores.

```bash
make up
```

The first time takes a few minutes, for the downloads. It starts a master, two workers, storage, and Kafka with made-up food orders, 5 every second.

| Page | |
|---|---|
| http://localhost:8081 | Flink, **live** cluster |
| http://localhost:8082 | Flink, **jobs** cluster |

## Ask something

```bash
make sql
```

The table `orders` is ready:

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS amount FROM orders GROUP BY city;
```

The numbers change while orders come in. Press `Q` to stop the query, and type `quit;` to leave.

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

## Stop

```bash
make down
```

This deletes the local data too.

## If something is wrong

| You see | Do |
|---|---|
| `port is already allocated` | Another program uses a port from 8081 to 8084. Stop it |
| A container restarts again and again | `make status`, then `docker logs <name>`. Often there is not enough memory |
| A query shows no rows | Look on http://localhost:8081: is a slot free? Every open query uses one |
