# The demo, step by step

One walk through the whole platform: from a Kafka topic to a tested job, a daily copy and a reviewed change. It takes about 40 minutes. You need nothing but the platform on your computer.

Prefer to watch? [The film on YouTube](https://youtu.be/VkEmBtmvldc) shows steps 1 to 13 on three Azure VMs, in 10 minutes.

**The story.** A food delivery company gets 5 orders every second in Kafka. Its customers are in MySQL. You want to see the sales live, keep them, and work on this as a team.

## Before you start

On real machines, follow [Run it on Azure](../getting-started/azure.md) instead of this part.

Begin with an empty platform. `make down` deletes everything that you made in it before.

```bash
make down
```

```bash
make up
```

Wait about 5 minutes before step 9, so that there are enough orders. Then open http://localhost:8080.

| Sign in as | Password |
|---|---|
| `admin@example.com` | `local-only-password` |

The menu follows your work: **Explore**, **Build**, **Operate**, **Set up**.

## 1. Add a table

A table gives names and types to the messages of a topic. You make it once, and everybody can use it.

1. **Tables → Add a table.**
2. **Kafka topic**: choose `orders`. The platform reads some messages and fills in the columns.
3. Change the type of `amount` from `DOUBLE` to `DECIMAL(10, 2)`. Money needs exact numbers.
4. Look at **Time column**: it is `order_time` already.
5. **Add table.**

![The form with the columns of the topic](../images/demo/add-table.png)

**You see** `orders` in the list. Flink has checked it.

## 2. Ask with live SQL

1. **Worksheets**, then **New worksheet**. Press the pencil at the right and name it `Orders per city`.
2. Write this, with a mistake: `citi` instead of `city`. It is underlined while you type. Then repair it.
3. Press **Run**, or Ctrl + Enter.

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
FROM orders
GROUP BY city
```

![Four cities, and numbers that go up](../images/demo/live-sql.png)

**You see** four rows. There are never more, but the numbers go up with each new order.

4. Press **Stop**. A live query only shows rows. It saves nothing.

Also try: **Read from → only new messages**, **CSV**, and **Query history** in the menu.

## 3. Connect a database

1. **Connections → Add a connection.**

| Field | Write |
|---|---|
| Name | `Shop` |
| Kind | MySQL |
| Server | `mysql` |
| Database | `shop` |
| User, password | `platform`, `local-only` |
| Certificate | **Trust any** |

2. **Try and save.** With a wrong password you get the reason, and nothing is saved.

![The dialog for a connection](../images/demo/connection.png)

3. **Tables → Add a table → In a database.** Choose `Shop` and `customers`, then **Add table**. Do the same for `tier_daily`. It is empty; step 9 fills it.
4. Make a new worksheet, and join Kafka with MySQL:

```sql
SELECT c.tier, COUNT(*) AS orders
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.tier
```

![Three tiers of customers, live](../images/demo/join.png)

**You see** three tiers. Nothing had to copy the customers to Kafka first. Press **Stop**.

## 4. Make a streaming job

A live query ends after 5 minutes. A job runs all the time.

1. Open the worksheet `Orders per city` and press **Save as job**.
2. **Name**: `Orders per city`.
3. **Write the results to → New table for these results.** Name it `orders_per_city`, choose **In Kafka**, and tick the key `city`.

![Where the results go, and the key](../images/demo/new-output.png)

4. **Create table**, then **Save job**. Nothing runs yet.
5. **Deploy → Deploy version 1.**

![The job runs](../images/demo/job.png)

**You see** *Running* after some seconds. You can close the browser; the job goes on. Look at the tab **Log**, too. To read the results, ask `SELECT * FROM orders_per_city` in a worksheet.

## 5. Change it safely

Cancelled orders should not count.

1. **Edit**, and add the line with `WHERE`:

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
FROM orders
WHERE status <> 'cancelled'
GROUP BY city
```

2. **What changes**: `Leave out cancelled orders`. Then **Save version**. Version 1 still runs.
3. **Versions → Version 2 → Test version 2 → Start the test.** Both versions read the same messages. The job and its table are not touched.

![Old and new numbers next to each other](../images/demo/test.png)

**You see** 4 changed rows with smaller numbers, as you wanted, and *It goes on from the saved state*.

4. **Deploy → Deploy version 2.** Under **Deployments** you see that it started where version 1 stopped. No order was lost or counted twice.

## 6. See a bad version go back

1. **Edit**: write `COUNT(DISTINCT customer_id)` instead of `COUNT(*)`, and save version 3.
2. **Deploy** it without a test.

![Version 3 failed, version 2 runs](../images/demo/went-back.png)

**You see** *Went back to version 2*. Version 3 counts another thing, so the saved state does not fit. The platform saw this, and started version 2 again by itself. To really use version 3, you would choose **Start without state**.

## 7. Keep every order in the lake

Kafka deletes old messages. Tables of the [lake](lake.md) stay.

1. **Streaming jobs → New job**, name `Keep all orders`:

```sql
SELECT * FROM orders
```

2. **New table for these results**: `lake_orders`, **In the lake**.
3. **Create table**, **Save job**, **Deploy**.

After about 30 seconds, ask in a worksheet:

```sql
SELECT COUNT(*) AS orders FROM lake_orders
```

**You see** one number, and the query ends. A table of the lake is read as it is now.

## 8. Copy a table by schedule

1. **Batch jobs → New batch job**, name `Copy customers`. Leave the schedule at every day.

```sql
SELECT * FROM customers
```

2. **New table for these results**: `lake_customers`, **In the lake**.
3. **Rows that are there already → Replace the whole table.** A customer that was deleted in MySQL is then gone in the copy, too.

![A copy that replaces the whole table](../images/demo/batch-copy.png)

4. **Save**, then **Run now → Start**.

**You see** *Succeeded*. `SELECT COUNT(*) FROM lake_customers` gives 500, also after a second run.

## 9. A batch job with two tasks

1. **Batch jobs → New batch job**, name `Sales per tier`.
2. **Every → Other (cron)**, and write `*/5 * * * *`: every five minutes. A real job of this kind runs each night, but you do not want to wait until then.
3. The first task is `per_tier`, and writes to `tier_daily`:

```sql
SELECT {{ day }}, c.tier, COUNT(*), SUM(o.amount)
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_time >= {{ start }} AND o.order_time < {{ end }}
GROUP BY c.tier
```

`{{ start }}` and `{{ end }}` are [the period of the run](batch-jobs.md#the-period-of-a-run): here the last full five minutes.

4. **Add a task**: `total`, which starts after `per_tier` and writes to `tier_daily`, too:

```sql
SELECT `day`, 'all', SUM(orders), SUM(revenue)
FROM tier_daily
WHERE tier <> 'all'
GROUP BY `day`
```

![The second task waits for the first](../images/demo/batch-tasks.png)

5. **Save**, then **Pause**, so that it does not start by itself. Then **Run now → Start**.

![A run with its two tasks](../images/demo/batch-run.png)

6. Ask `SELECT * FROM tier_daily` in a worksheet.

![Three tiers and the total](../images/demo/batch-result.png)

**You see** four rows. They are in MySQL, where any other program can read them. A second run replaces them, because the table has a key.

## 10. Python, where SQL is not enough

1. **Functions → New function**:

```python
from pyflink.table.udf import udf


@udf(result_type="STRING")
def size_of(amount):
    return "large" if amount > 20 else "small"
```

2. **Try it** with `30` and `5`, one on each line, and press **Run**. Then **Save function**.

![A function that was tried with two values](../images/demo/function.png)

3. **Streaming jobs → New job**, name `Order sizes`, into a new table `lake_sizes` in the lake. Then deploy it:

```sql
SELECT order_id, amount, size_of(amount) AS size
FROM orders
```

**You see** *Cluster: python* on the page of the job. Python cannot slow down the SQL jobs.

## 11. Work as a team

1. **People → Add a person**: Mai, `mai@example.com`, team `Data Team`, role **Editor**, and a password with at least 12 characters.
2. **Sign out** (at the bottom of the menu), and sign in as Mai. Connections cannot be changed now, and *People* is gone from the menu.
3. Open the job `Orders per city` and press **Edit**. Count only what was delivered: `WHERE status = 'delivered'`. Save it.

**You see** that version 4 waits for a review. Nobody can deploy it yet, and version 2 runs on.

4. Sign out, and sign in as the admin again. **Reviews** shows what is different from version 3, which was approved last.

![A review: the old and the new line](../images/demo/review.png)

5. **Approve** it, or write a comment and **Send back**.
6. **Audit log** says who did what, and when.

![The audit log](../images/demo/audit.png)

## 12. Look after it

1. **Operations**: how full the clusters are, jobs with a problem, and the last alerts.

![Clusters and their slots](../images/demo/operations.png)

2. Open `Orders per city` → **Metrics**: rows per second, messages that wait, and how busy it is. The first numbers come after a minute.

![Charts of the job](../images/demo/metrics.png)

3. **Lake → `lake_orders` → Merge files now.** Many small files become few large ones. The platform also does this by itself when it pays off.

![Files before and after](../images/demo/lake.png)

## 13. See that it is real

Everything above went through the platform's own pages. Now ask Flink and the storage themselves.

On your computer, open http://localhost:8082. On [Azure](../getting-started/azure.md), open a tunnel for it first: `ssh -L 8082:localhost:8082 …`.

1. **Overview**: the jobs that run now, with the names that you gave them.

![Flink's own page: two jobs run](../images/demo/flink-overview.png)

2. **Completed Jobs**: old versions, tests, and the tasks of the batch jobs. The number at the end of a name belongs to one start of it.

![Jobs that are over](../images/demo/flink-completed.png)

3. **Task Managers**: one line for each worker, with its address.

![Two workers](../images/demo/flink-workers.png)

The live queries are on port 8081, and the jobs with Python on port 8085.

4. On Azure, open the storage account in the portal, then **Storage browser → Blob containers**. `flink-lake` has the rows of the lake, and `flink-state` the saved states of the jobs.

![The newest files of the lake, as Azure lists them](../images/demo/azure-lake.png)

**You see** new files all the time, while the job *Keep all orders* runs.

## 14. Lose a machine, and add one

This part is not in the film, because it needs a terminal.

On your computer, pull the plug of worker 2:

```bash
docker kill $(docker ps -q --filter label=com.docker.compose.project=flink-worker-2)
```

**You see** that jobs which ran there show *Restarting*, and after less than a minute *Running* again. They go on from their last saved state on worker 1.

Start worker 2 again, and add a third one:

```bash
make worker N=2
```

```bash
make worker N=3
```

**You see** more slots under **Operations**. Nothing on the master has changed.

## When you are done

```bash
make down
```

This deletes all local data.

## If something is different

| You see | Do |
|---|---|
| Not enough free slots | Two workers have 4 slots for SQL jobs. Stop a job, or `make worker N=3` |
| Step 9 gives no rows | There were no orders in the last full five minutes yet. Wait, and press **Run now** again |
| `orders_per_city` exists already | You did the demo before. Start with `make down`, or use another name |

## The film

`make demo` does steps 1 to 12 by itself on an empty platform (13 too, when `STORAGE_ACCOUNT` and `STORAGE_KEY` are set), films them, and takes the pictures of this page again. **It deletes the tables, jobs and people of the local platform first.** The film is then in `apps/web/test-results/demo/demo.mp4`. It needs `ffmpeg`.
