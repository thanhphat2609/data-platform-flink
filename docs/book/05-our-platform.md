# 5. What we built

Data Platform Flink is a small platform with the same ideas. It is a practice project, not a copy. Grab and Netflix have many engineers and very many machines. We wanted to know how much of the thinking fits on three small ones.

## The picture

![One master decides, and the workers do the work](images/platform.svg)

One **master** machine has the web page, the program behind it (the API), and the planning parts of Flink. The **workers** run the jobs. To get more power, you start one more worker. It needs only two things: its own name, and the address of the master.

Everything runs in Docker. The results that must not be lost are not on the workers. Saved states and tables go to shared storage, so any worker can take over a job.

## What we took from Grab

| Grab's idea | In our platform |
|---|---|
| A SQL page on the SQL Gateway | **Worksheets**, with live rows |
| No notebooks | Worksheets to explore, jobs to run |
| From a query to a job with a form | **Save as job**, then **Deploy** |
| Save, stop, start, check, go back | Every deployment, by itself |
| A second person approves | **Reviews**: an admin approves what an editor saves |
| Shadow testing | **Test version 2**, beside the one that runs |
| Choosing the right size | Advice from simple rules, and a person decides |

The last line is different on purpose. After reading about 6 restarts in 30 minutes, we did not build scaling by itself. The platform watches a job and says, for example, that it needs less. A person presses the button.

## What we took from Netflix

| Netflix's idea | In our platform |
|---|---|
| One central catalog | **Apache Polaris**, on the master |
| Services look after the tables | The platform does it, and users need not ask |
| Only if it is worth it | It measures first, and merges after about 50 small files |
| Janitors | Old versions go after 48 hours, lost files after 72 |
| Mistakes while typing | The SQL page underlines them |

## Where we went another way

**Batch jobs are first-class.** The posts of Grab that we read are about streams. But a manager who wants one table each morning does not need a stream. So our platform has batch jobs with a schedule, with several tasks that wait for each other, and with new attempts when one fails.

**Three clusters, not one.** Live queries, SQL jobs and Python jobs each have their own Flink cluster on the same machines. A heavy question in a worksheet cannot take memory from a job that must not stop.

There is a second reason, and we found it by accident. A job must save its state often. But when saving is on, a live query shows its rows only *after* each save. In our first test, a query for 20 rows seemed to do nothing at all. The live cluster therefore does not save, and the rows come at once.

**Kafka is not required.** A batch job can read MySQL directly. A new database needs a connection, not a new pipeline.

**Docker, not Kubernetes.** For three machines, one more large system to learn is not worth it. The price: nothing adds machines by itself, and when the master is lost, jobs wait until it is back.

## A feature we removed

At one point there was a third kind of job: **Ingestion**, a short form that copied a topic or a table into the lake, like Grab's one-click page.

It worked. But behind it was a normal streaming job. So there were three places to make a job, and people had to learn which one to use. We took it out. A copy is now one line of SQL in a normal job:

```sql
SELECT * FROM customers
```

Grab removed its notebooks, and we removed our short form. A good idea at one company can be one page too many at another.

## Rules the platform never breaks

- **The user writes one `SELECT`.** Everything else, such as creating tables with their passwords, the platform writes itself. So nobody can read a password from a query, or send data to another server.
- **A version never changes.** An edit makes a new version. What ran last Tuesday can always be found again.
- **A change never loses state.** If the state cannot be saved, the change does not happen.
- **The check is in the API.** The page hides what you may not do, but the program behind it decides.
