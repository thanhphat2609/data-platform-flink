# Operations

For the people who look after the platform.

## Is everything all right?

*Operate → Operations* shows how full both clusters are, the jobs that have a problem now, and the last 100 alerts. When all slots are used, nothing more can start: [add a worker](../getting-started/local.md#add-a-worker).

![Two clusters and their slots, a job that failed, and the alerts](../images/operations-light.png)

## How a job is doing

Open the job, then **Metrics**: the last hour, day or week.

| Chart | What it tells |
|---|---|
| Rows per second | What the job reads and writes |
| Messages that wait | Already in Kafka and not yet read. **When it grows, the job is too slow** |
| Busy | Of the busiest part. Near 100 %, give the job a higher parallelism |

![Three charts of a running job](../images/metrics-light.png)

A line has a hole where the job did not run. The numbers are taken once a minute, only of streaming jobs, and kept for 7 days.

## The size of jobs

*Operations → Size of jobs* lists running jobs that should be larger or smaller. The rules are simple, on the numbers of the last day:

| Advice | When |
|---|---|
| Too small | It is more than a minute behind and over 80 % busy; or it keeps up, but is over 80 % busy |
| Look at it | It is behind, but not busy. More slots do not help: the place it writes to may be slow, or most of the work is about one key |
| Too large | In a whole day it was hardly ever more than 25 % busy, and it uses more than one slot |

Nothing is changed by itself: a new size is a new version, made by the team of the job.

## Alerts

A message is sent when

- a streaming job fails, or tries to start again for more than 5 minutes,
- a new version is not healthy, or was taken back,
- a run of a batch job fails,
- the files of a table of the lake could not be looked after.

*Set up → Alert channels*: make an incoming webhook in Slack, or in any chat that takes `{"text": "…"}`, and paste its address. A channel gets the alerts of one team, or of all. It is saved only if it takes a first message. The address is stored locked, because who knows it can write there.

A channel that does not answer is tried three times. Then the reason stands next to the alert under *Operations*.

## Saved state

The platform keeps the saved states of the newest 5 deployments of each job, and deletes older ones once an hour. When a job is deleted, all of its saved states go. Checkpoints that Flink left behind after a crash are not found by this.

## Backups

Everything the platform knows is in Postgres on the master: people, tables, worksheets, jobs, history, and which files belong to each table of the lake. The container `backup` writes it to a file every day and keeps the newest 14.

**On a real master, set `BACKUP_DIR` to a folder of the shared storage.** The default is a volume on the same disk, which is lost together with the machine. And keep `SECRET_KEY` somewhere else: it is not in the backup, and without it nobody can unlock the passwords of connections.

```bash
docker exec flink-master-backup-1 /backup.sh now
```

To put the newest one back, stop the API and the catalog first:

```bash
docker stop flink-master-api-1 flink-master-catalog-1
```

```bash
docker exec flink-master-backup-1 /backup.sh restore
```

```bash
docker start flink-master-api-1 flink-master-catalog-1
```

Jobs run on meanwhile. The API finds them again when it starts.

**Tables of the lake go back to the time of the backup too.** Rows that were written after it are gone from them. Start their [ingestions](ingestion.md) again without state, so that everything is copied anew. This works with a backup of the last 48 hours only: [older files of the lake are deleted](ingestion.md#its-files-are-looked-after).

## Settings of the API

| Setting | Default | |
|---|---|---|
| `DPF_REVIEWS` | `true` | An admin approves what editors save |
| `DPF_PUBLIC_URL` | `http://localhost:8080` | For the links in alerts |
| `DPF_ALERT_AFTER_RESTARTING_SECONDS` | 300 | How long a job may try to start again before an alert |
| `DPF_SAMPLE_EVERY_SECONDS` | 60 | How often the numbers for the charts are taken |
| `DPF_STATES_TO_KEEP` | 5 | Saved states of each job |
| `DPF_CLEAN_UP_EVERY_SECONDS` | 3600 | How often old states are deleted |
