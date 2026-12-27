# 6. The demo, step by step

This chapter walks through the platform with one story. The same steps are in the project as a guide (`docs/guides/demo.md`) with every button and all the SQL, and [as a film on YouTube](https://youtu.be/VkEmBtmvldc), 10 minutes long. Film and pictures are from three real machines in Azure. Here you see **why** each step is there.

**The story.** A food delivery company gets 5 orders every second in Kafka. Its customers are in MySQL.

## Step 1. Give the data names

A Kafka message is only text. In **Tables**, you choose a topic, and the platform reads some messages and suggests the columns.

![The columns are filled in from the newest messages](../images/demo/add-table.png)

*The idea behind it:* one person does this once, and then everybody can use the table. Grab does the same with its catalog.

## Step 2. Ask, and see it move

In a **worksheet** you write the query from chapter 2 and press **Run**.

![Four cities, and the numbers go up](../images/demo/live-sql.png)

Four rows appear, and stay four. Only the numbers change. This is the moment when most people understand what a stream is.

## Step 3. Join two worlds

Add the MySQL database as a **connection**. Then one query can use both: orders from Kafka, customers from MySQL.

```sql
SELECT c.tier, COUNT(*) AS orders
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.tier
```

![Orders from Kafka, joined with customers from MySQL](../images/demo/join.png)

Nobody had to copy the customers into Kafka first.

## Step 4. Let it run

A live query stops when you leave. **Save as job** turns it into something that stays. You choose where the results go, and press **Deploy**.

![The job runs, and saves its state regularly](../images/demo/job.png)

Look at *Last saved state*. This is the checkpoint from chapter 2.

## Step 5. Change it, but test first

Cancelled orders should not count. You add one line to the SQL, and version 2 exists. Version 1 still runs.

Now **Test version 2**. Both versions read the same messages, and the platform compares the results.

![What would change: the old numbers and the new ones](../images/demo/test.png)

*The idea behind it:* Grab's shadow testing. The difference: here you do not only see that the new version is stable, you see which rows would change.

Then you deploy, and version 2 goes on from the saved state of version 1. No order is lost or counted twice.

## Step 6. Break it on purpose

Version 3 counts different customers instead of orders. You deploy it without a test.

![Version 3 failed, and version 2 runs again](../images/demo/went-back.png)

It fails. The saved state holds a number of orders, and the new SQL needs a list of customers. The platform sees the failure and starts version 2 again, from the state that it saved before. You did nothing.

This is the most important minute of the demo. Anybody can show a job that starts.

## Step 7. Keep it

Kafka deletes old messages after some time. A second job, `SELECT * FROM orders`, writes every order into the **lake**, as an Iceberg table. When you ask that table, the query ends, because it reads one snapshot: the table as it is now.

## Step 8. Copy a table every day

The first **batch job** copies the customers into the lake once a day, and replaces the whole table.

![A copy that replaces the whole table](../images/demo/batch-copy.png)

For Iceberg, "replace everything" is one new list of files. A reader sees all the old rows or all the new ones, never an empty table in between.

## Step 9. Two tasks in a row

The second batch job is the manager's table. The first task sums up the sales for each kind of customer. The second one adds the total, and waits for the first.

![The second task starts after the first](../images/demo/batch-tasks.png)

![Three kinds of customers and the total](../images/demo/batch-result.png)

The SQL has `{{ start }}` and `{{ end }}` in it. The platform puts in the period of each run. So when Tuesday's run is repeated on Friday, it still computes Tuesday.

## Step 10. A little Python

SQL cannot say everything well. A **function** in Python is written once, tried with some values, and used in SQL like any other.

![A function, and the values to try it with](../images/demo/function.png)

Python jobs run in their own cluster, so a slow function cannot disturb the SQL jobs of others.

## Step 11. Work as a team

Mai is an editor. Mai changes the job and saves version 4, but cannot deploy it. An admin sees what is different, and approves it or sends it back.

![A review: red lines go, green lines come](../images/demo/review.png)

The **audit log** keeps who did what, and when. This is Grab's "easy click with an approval behind it".

## Step 12. Look after it

![How full the clusters are](../images/demo/operations.png)

**Operations** shows the slots: is there room if a worker is lost? **Lake** shows the tables, and what was done for them.

![Many small files became a few](../images/demo/lake.png)

Here, 11 small files of the orders became 1, because somebody pressed the button. Without it, the platform does this by itself, but only when it pays off, after about 50 files.

## Step 13. See that it is real

Until now, everything went through the platform's own pages. A careful viewer asks: does Flink really do this? So the demo opens Flink's own page.

![Flink's own page: the two jobs, with the names that you gave them](../images/demo/flink-overview.png)

And it looks into the storage account, where the lake is.

![The newest files of the lake, as Azure lists them](../images/demo/azure-lake.png)

This list is chapter 4 in real life. A `.parquet` file has the rows. A `snap-….avro` file is a snapshot. A `metadata.json` file is what the catalog points to.

## Step 14. Lose a machine

The last step is not in the film. You stop a worker in the middle of the work. Its jobs start again on the other one, from their last saved state. This was tried on the machines in Azure, too.

## How to show it in ten minutes

If you have little time, show steps **2, 5, 6 and 9**: live rows, a tested change, a failure that repairs itself, and a scheduled job. They answer the four questions from chapter 1 better than any slide.
