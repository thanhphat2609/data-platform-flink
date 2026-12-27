# Roadmap

A self-service platform for Apache Flink: explore with live SQL, then turn a working query into a streaming or batch
job. It runs on Docker, on one master machine and as many workers as needed.

**Now:** milestones 0 to 8 are built, and milestone 9 runs: one master and two workers on Azure. Still open there: a third
worker, and the first run of the deploy workflow.

## Principles

1. **SQL first.** Most users only need SQL. Python is for what SQL cannot say well.
2. **Worksheets to explore, jobs to run.** No notebooks: a streaming query never ends, so cells do not fit.
3. **Streaming and batch are different job types.** A streaming job starts, stops and upgrades. A batch job has a
   schedule.
4. **Docker only.** To scale, start the same worker file on one more machine.
5. **Features first, real VMs last.** Until then one machine plays the master and the workers, with the same files.
6. **Every milestone is one pull request** with tests, docs, the diagram, and screenshots when the UI changes.

## Milestones

| # | Milestone | Done when |
|---|---|---|
| **0** (built) | **Foundation.** Repo rules, CI, docs, the Flink image, a local master and two workers | One command starts everything with sample Kafka data |
| **1** (built) | **Live SQL.** Worksheet, saved tables, errors while typing | You query Kafka in the browser, with row and time limits |
| **2** (built) | **Streaming SQL jobs.** Save as job, deploy, savepoints, logs | A job survives losing a worker, and a bad upgrade rolls back |
| **3** (built) | **Batch SQL jobs.** Schedules, a graph of tasks, retries; read MySQL and SQL Server directly | A daily job runs after the job it depends on |
| **4** (built) | **Users and operations.** Roles, approvals, audit log, alerts, metrics | Each person can do only what their role allows |
| **5** (built) | **PyFlink.** Python functions in SQL, then full jobs, on a cluster of their own | A `.py` job deploys and upgrades like a SQL job |
| **6** (built) | **Iceberg catalog.** One central catalog; Kafka topics and databases into tables of the lake | A new table is set up in minutes |
| **7** (built) | **Iceberg maintenance.** Compaction, snapshot expiry, orphan files | Files are merged only when needed, without stopping jobs |
| **8** (built) | **Safer releases.** Shadow testing, scaling advice | A new version is tested beside the old one |
| 9 | **Real VMs on Azure.** One master and two workers | Everything works there, and a third worker joins easily |

## Checklists

### 0. Foundation

- [x] Rules in `CLAUDE.md`, checked by `scripts/check_structure.py`
- [x] Flink image with the Kafka connector, pinned by checksum
- [x] Master and worker as separate Compose files; every address is a setting
- [x] Sample `orders` topic, filled all the time
- [x] Tests: query Kafka, lose a worker, restart the JobManager, add a third worker
- [x] Docs, decisions and research

### 1. Live SQL

- [x] API and web app, sign-in
- [x] Worksheet with tabs; `SELECT` only; row and time limits; stop
- [x] Tables saved in Postgres, with columns filled in from the topic, and loaded into every session
- [x] Errors shown while typing; names of tables and columns while typing
- [x] Query history, CSV, light and dark, phone width
- [x] Tests in a browser against the real cluster, in CI

### 2. Streaming SQL jobs

- [x] Save a query as a job, with a new table and topic for its results, made from its columns
- [x] Versions that never change; Flink checks each one before it is saved
- [x] Deploy: save the state, stop, start, check that it is healthy; go back by itself if it is not
- [x] Stop with saved state, and go on later, also from the state of an older version
- [x] How each job is doing, seen from the cluster all the time
- [x] The log of one job, from all workers

### 3. Batch SQL jobs

- [x] Connections to MySQL and SQL Server, with encrypted passwords; tables and columns read from the database
- [x] Jobs with tasks that depend on each other, checked by Flink before they are saved; versions
- [x] Schedules in a time zone, start after another job, start by hand, pause
- [x] The period of a run in the SQL, and runs for past days
- [x] Retries, time limit, cancel, go on from the task that failed
- [x] A page for each run: the graph, the reason of a failure, the log
- [ ] A test with a real SQL Server (it needs somebody to accept its license terms)

### 4. Users and operations

- [x] Roles and teams: everybody looks, a team changes its own things, admins look after all
- [x] People: add, change, delete, new passwords; wrong passwords are slowed down
- [x] Reviews: what an editor saves runs only after an admin has approved it, with the difference shown
- [x] Audit log with search
- [x] Alerts to webhooks for one team or all; nothing is lost when the API restarts
- [x] Charts of each streaming job: rows, waiting messages, how busy
- [x] A page for both clusters and for jobs that have a problem
- [x] Old saved state is deleted
- [x] Daily backups of the platform's database, and a test that restores one

### 5. PyFlink

- [x] Python functions with versions: write, try with some values, save; mistakes show with their line
- [x] Functions in the SQL of streaming jobs and batch tasks; a version of a job keeps the versions of its functions
- [x] Whole streaming jobs in Python, with the same versions, reviews, deploys and going back as SQL
- [x] A cluster of its own for them, and a runner that checks and starts them
- [x] One image with pinned libraries

### 6. Iceberg catalog

- [x] One central catalog, with its data in the platform's Postgres and its backup
- [x] Tables of the lake in worksheets, streaming jobs and batch jobs, as source and as target
- [x] Streaming jobs that follow every change of a database
- [x] Copies by schedule that replace the whole table (added after milestone 8)
- A form for copies was built, and removed again: [decision 0008](adr/0008-no-ingestion-feature.md)
- [x] The same on Azure storage (milestone 9)

### 7. Iceberg maintenance

- [x] The size of each table and its files, measured from the catalog alone
- [x] Small files are merged when enough of them are there, while copies and jobs go on
- [x] Old versions and lost files are deleted, late enough for a backup and for slow jobs
- [x] Each piece of work is written down, with the numbers before and after; a failure is told to the team
- [x] A page for all of it, with buttons to do it now

### 8. Safer releases

- [x] A version is tested beside the one that runs, on the same messages, without touching the job or its table
- [x] The rows that would be different, with the old and the new values
- [x] The saved state is tried with a copy, for jobs that write to Kafka
- [x] The result is shown in the review and before a deploy
- [x] Advice about the size of each job, from its numbers

### 9. Real VMs on Azure

- [x] The same Compose files on real machines, with the network of each machine: `infrastructure/prod`
- [x] States and the lake in Azure Blob Storage
- [x] One script puts a new version on all machines; a workflow calls it, with a switch to turn it off
- [x] The whole [demo](guides/demo.md) runs there
- [x] A lost worker: its jobs go on from their saved state on the other one
- [x] All machines restart, and everything comes back by itself
- [ ] The first run of the deploy workflow
- [ ] A third worker joins


## Known limits

- Python can read what its container can, such as the key of the storage. It is for people you trust, with reviews on.
- Python functions cannot be called in worksheets, and batch tasks cannot be whole Python programs.
- Functions for pandas and functions that sum up many rows work in jobs, but not under **Try it**.
- Checkpoints that Flink leaves behind after a crash are not deleted by the platform.
- Sign-in is with a password only: no single sign-on, and no mail to reset a password.
- Backups are on the master's own disk until `BACKUP_DIR` points to shared storage.
- A result can reach Kafka twice after a crash (at least once). With a key this does no harm.

- One table of the lake is looked after at a time. With hundreds of busy tables this would be too slow.
- The saved state of a job that writes into the lake or a database is tried only by a deploy, not by a test.
- Batch jobs cannot be tested beside the version in use.
- A streaming job that reads the lake cannot go on after a stop of more than 48 hours.
- Nobody is told when a column of a source changes. A table of the lake cannot get a new column.
- A streaming job does not see it when a table that it reads is replaced as a whole.
- Everything in the lake is open to everybody who signs in. There are no rights for each table.

## Not tested yet

- SQL Server as a source, as a target, and following its changes.
- The catalog going away while jobs write.
- Merging files of large tables, with many gigabytes.
- Tests of versions with input of many gigabytes, and the advice about sizes on a busy cluster.
- Alerts to a real Slack. The tests use a small server that takes the same message.
- On real VMs: a third worker, a deployment from GitHub, and more than one demo's worth of data.
- Losing the whole master machine, or the shared storage. The JobManager alone is tested.

## Maybe later

Notebooks for exploring only, machine-learning autoscaling, more than one master, Java and Scala jobs.
