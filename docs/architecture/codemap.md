# Codemap

Where to find what. **Add a line when you add a file**: CI checks that every file in `infrastructure`, `scripts` and `tests` is here.

## The repository

| Place | What it is |
|---|---|
| `infrastructure/` | the Flink image, the master, the worker, and the local cluster |
| `tests/` | tests against a running cluster |
| `scripts/` | tools for the repository |
| `docs/` | these pages |
| `.github/` | CI, the pull request template, code owners |
| `.devcontainer/` | the Codespace |
| `Makefile` | the commands: `make help` |
| `pyproject.toml` | settings of pytest and ruff |

## Infrastructure

| File | What it does |
|---|---|
| `infrastructure/README.md` | What each folder is for |
| `infrastructure/flink/Dockerfile` | One image for every Flink process: Flink, the Kafka connector, S3 and Azure storage |
| `infrastructure/flink/shared.yaml` | Flink settings that are the same everywhere |
| `infrastructure/master/docker-compose.yml` | The master: ZooKeeper, and a JobManager and SQL Gateway for each cluster |
| `infrastructure/worker/docker-compose.yml` | A worker: a TaskManager for each cluster |

## The local cluster

| File | What it does |
|---|---|
| `infrastructure/non-prod/cluster.env` | Addresses, storage and sizes of the local cluster |
| `infrastructure/non-prod/master-ports.yml` | Opens the master's ports on `127.0.0.1` |
| `infrastructure/non-prod/services.yml` | Object storage, Kafka and the sample orders |
| `infrastructure/non-prod/sample-data/orders.sql` | The table `orders` for Flink SQL |
| `infrastructure/non-prod/sample-data/produce-orders.sh` | Writes made-up orders to Kafka all the time |
| `infrastructure/non-prod/scripts/cluster.sh` | Start, stop, scale, open a SQL prompt. `make` calls it |
| `infrastructure/non-prod/scripts/create-bucket.sh` | Creates the bucket for Flink's state |

## Tests

| File | What it does |
|---|---|
| `tests/cluster/conftest.py` | The two clusters, two healthy workers before each test, a streaming job with state |
| `tests/cluster/flink.py` | A small client for the JobManager and the SQL Gateway |
| `tests/cluster/http.py` | JSON over HTTP, and "wait until" |
| `tests/cluster/machines.py` | Start, stop and kill the local machines |
| `tests/cluster/test_live_sql.py` | A live query reads Kafka and does not use the jobs cluster |
| `tests/cluster/test_recovery.py` | A job survives a killed worker and a killed JobManager |
| `tests/cluster/test_scaling.py` | A third worker joins by itself |

## Scripts

| File | What it does |
|---|---|
| `scripts/check_structure.py` | File size, line length, and this list |
