# Infrastructure

Docker Compose only. Each machine runs one Compose file:

| Machine | File |
|---|---|
| Master | `infrastructure/master/docker-compose.yml` |
| Every worker | `infrastructure/worker/docker-compose.yml` |

On your computer, `infrastructure/non-prod` starts the same two files as separate Compose projects, so each acts like a machine of its own. It adds what real machines get from elsewhere: Kafka, object storage and a MySQL database with customers.

On real machines, `infrastructure/prod` adds to the same two files that the containers use the network of the machine itself, so the workers reach the master at its private address. How to set it up: [Run it on Azure](../getting-started/azure.md).

## One address for each machine

Every file has a small container called `node`. It does nothing but own the network; the other containers share it. So a machine has one address and each process has its own port, as on a real server.

| Port | On | What |
|---|---|---|
| 2181 | master | ZooKeeper |
| 6123, 6124 | master | JobManager live: messages, files |
| 6223, 6224 | master | JobManager jobs: messages, files |
| 6323, 6324 | master | JobManager python: messages, files |
| 8080 | master | The web app and the API |
| 8081, 8082 | master | Flink's pages: live, jobs |
| 8083, 8084 | master | SQL Gateway: live, jobs |
| 8181 | master | The catalog of the lake. Workers must reach it |
| 8085 | master | Flink's page: python |
| 8086 | runner | Checks and starts jobs with Python. It has an address of its own |
| 6131, 6132 | worker | TaskManager live: messages, data |
| 6231, 6232 | worker | TaskManager jobs: messages, data |
| 6331, 6332 | worker | TaskManager python: messages, data |

Flink has no sign-in of its own. **Whoever reaches these ports can run code on the cluster.** Locally, only the ports from 8080 to 8085 are open, and only on `127.0.0.1`. On real machines a firewall must keep all of them inside the private network. Between the machines all ports must be open: Flink also uses random ones, for the rows of a live query and for its numbers.

## Settings

The Compose files hold no address, size or password. They read these settings (local values: `infrastructure/non-prod/cluster.env`):

| Setting | Meaning |
|---|---|
| `FLINK_IMAGE` | The image; the same on every machine |
| `MASTER_HOST` | Address of the master |
| `WORKER_HOST` | Name of this worker; workers only |
| `PLATFORM_NETWORK` | The Docker network |
| `STATE_URI` | Where checkpoints and savepoints go |
| `STORAGE_PROPERTIES` | Flink settings to reach that storage. Holds a key: never commit a real one |
| `CHECKPOINT_INTERVAL` | How often a job saves its state |
| `JOBMANAGER_MEMORY`, `TASKMANAGER_MEMORY`, `TASKMANAGER_CPUS` | Limits of each process |
| `SLOTS_LIVE`, `SLOTS_JOBS`, `SLOTS_PYTHON` | How many tasks run at once on each worker |
| `PYTHON_TASKMANAGER_LIMIT` | Memory of the TaskManager for Python: `TASKMANAGER_MEMORY`, and about 250 MB for each function that runs at once |
| `RUNNER_IMAGE`, `RUNNER_MEMORY` | The runner. Its image is built from `FLINK_IMAGE` |
| `KAFKA_BOOTSTRAP` | Where the API finds Kafka |
| `DATABASE_PASSWORD` | Password of the platform's own Postgres |
| `SECRET_KEY` | Encrypts the passwords of connections. At least 32 characters. Keep a copy: without it they are lost |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The first person who can sign in. Used only while there are no users |
| `PUBLIC_URL` | The address that people open, for the links in alerts |
| `REVIEWS` | `true`: an admin approves what editors save |
| `BACKUP_DIR`, `BACKUPS_TO_KEEP` | Where the daily backups go, and how many stay. On a real master: a folder of the shared storage |
| `LAKE_LOCATION` | Where the files of the lake go |
| `LAKE_STORAGE`, `LAKE_FILES` | JSON: what the catalog knows about that storage, and what Flink needs besides. Holds a key |
| `LAKE_SECRET` | The password of the platform at the catalog. At least 32 characters. The catalog takes it when it starts for the first time |
| `AWS_…` or `AZURE_…` | How the catalog itself reaches the storage. Not needed on an Azure machine with an identity of its own |
| `SAMPLE_HOST` | Real machines only: the worker that runs the sample Kafka and MySQL. The deploy script sets it |
| `COOKIE_SECURE` | `true` with https. `false` only for http on one computer |

## Versions

| Part | Version | Why |
|---|---|---|
| Flink | 2.2.2, Java 17 | The Kafka connector and Iceberg both support it |
| Kafka connector | 5.1.0-2.2 | Made for Flink 2.2; checked by checksum in the build |
| JDBC connector | 4.1.0-2.2 | Reads MySQL (driver 9.7.0) and SQL Server (driver 13.6.3) |
| Iceberg | 1.12.0 | Made for Flink 2.2. Files on S3 and Azure |
| CDC connectors | 3.7.0-2.2 | Follow the changes of MySQL and SQL Server |
| Polaris | 1.9.1 | The catalog of the lake |
| Python, PyFlink | 3.12, 2.2.2 | For Intel and AMD processors only. Docker translates it on others, slowly |
| ZooKeeper | 3.9.7 | |
| PostgreSQL | 16 | Holds everything the platform knows |
| Kafka | 4.1.1 | Local only |
| MySQL | 8.4 | Local only; the sample database `shop` |
| RustFS | 1.1.0 | Local only; stands in for Azure Blob |

## Not tested

A third worker on real machines, and an Azure storage account with a hierarchical namespace.
