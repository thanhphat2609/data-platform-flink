# 2. Flink in plain words

## A query that never ends

Ask a normal database "how many orders are there?" and it gives one number. The question is over.

Ask the same of a **stream**, and the answer is never finished. A new order comes, and the number is wrong again. Apache Flink is a program for such questions. It keeps the answer, and corrects it with every new message.

```sql
SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
FROM orders
GROUP BY city
```

In a database, this returns four rows for four cities and stops. In Flink, the same four rows stay on the screen, and the numbers go up.

## State: what Flink has to remember

To add one to the count of a city, Flink must know the count so far. This memory is called **state**.

![Flink remembers the numbers so far, and saves them regularly](images/state.svg)

State makes streaming powerful, and it also makes it hard:

- A web server that crashes is started again, and nothing is lost. It had nothing to remember.
- A streaming job that crashes has lost its memory, unless somebody saved it.

Almost every rule in this book comes from this one fact.

## Checkpoints and savepoints

Flink saves the state of a running job again and again, together with its place in Kafka. Each such copy is a **checkpoint**. After a crash, Flink loads the last one, goes back to that place in Kafka, and continues.

Why the place in Kafka, too? Because the state and the place must fit together. If the state knows 500 orders, Flink must continue with order 501. One earlier, and an order counts twice. One later, and an order is lost.

A **savepoint** is the same kind of copy, but a person asks for it, usually before a change. It is like saving a game before a difficult level.

| | Checkpoint | Savepoint |
|---|---|---|
| Who makes it | Flink, by itself | A person or a platform |
| When | Every few seconds or minutes | Before a planned change |
| What for | To survive a crash | To move to a new version |

The copies must not be on the machine that runs the job. If that machine is lost, the copy would be lost with it. So they go to shared storage.

## Who does the work

A Flink cluster has two kinds of programs:

- The **JobManager** plans. It decides who does what, and when to save.
- The **TaskManagers** work. Each has a number of **slots**, and a slot is a place for a piece of a job.

![One JobManager plans, and the TaskManagers do the work in their slots](images/cluster.svg)

When a TaskManager is lost, the JobManager notices and starts its pieces on another one, from the last checkpoint. This works only if there are free slots. So a cluster that is always 100% full is not efficient. It is one crash away from trouble.

## Three ways to talk to Flink

- **Java or Scala.** Full control, and the most work.
- **SQL.** Most questions fit, and many people know it already.
- **Python.** Useful where SQL is clumsy, for example to clean up text.

For SQL there is a ready door, the **SQL Gateway**. A program sends it SQL over HTTP. The gateway checks the SQL, starts it in the cluster, and hands back the rows. It is a small part of Flink, but in the next chapter it changes everything.
