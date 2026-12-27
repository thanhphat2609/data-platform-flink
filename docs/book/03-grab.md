# 3. What Grab does with Flink

Grab runs rides, food delivery and payments in eight countries of Southeast Asia. Its streaming team is called **Coban**. Between 2023 and 2026 the company described, post by post, how its way of working with data changed.

The posts are most useful when read as one story. The team did not find the best answer at once. It built something, saw what was wrong, and built it again.

## Step 1: one web page instead of code (November 2023)

At first, a team that needed a Kafka topic or a pipeline had to write **Terraform** code, and Coban reviewed every change. Grab lists what was wrong with that. The pipeline that applied the changes failed often. Coban had to read every request. A change could even touch the resources of another team. And only people who knew Terraform could use it at all.

The answer was a web page in front of the same code. A user fills in a form. A program behind it, Heimdall, writes the Terraform and opens a merge request. For production, somebody who owns the code has to approve it, usually a teammate of the person who asked.

> **The idea:** the click is easy, but behind it there is still a change that was written down and approved by a second person.

## Step 2: changes that can go wrong safely (May 2023)

A little earlier in the same year, Grab had solved another problem: deploying a new version of a Flink job was stressful. In the old way, the running job was deleted first. If the new one failed, somebody had to go back by hand, and state could be lost.

Two well-known methods from web services do not fit here. Grab explains why:

- **Canary:** send, for example, 5% of the traffic to the new version. But a job that joins two streams needs *all* the data. With 5% its results are simply wrong.
- **Blue-green:** run both and switch. But the two versions see different data at different times, so their states drift apart.

So Grab made its own order of steps:

![A safe deployment: save first, check afterwards, go back if needed](images/deploy.svg)

The place in Kafka is part of the savepoint. So when the old version comes back, it reads again what the broken version had read, and no message is lost.

## Step 3: notebooks for exploring (early 2024)

Data in Kafka was hard to look at. People waited until it had arrived in the data lake. Grab gave them **Zeppelin** notebooks, where they could write SQL on live topics.

## Step 4: no more notebooks (2025)

The next year, Grab replaced them, and said openly why:

- **Too slow to start.** Each user got a cluster of their own, and that took about 5 minutes. Fewer people used it than expected.
- **Behind on versions.** Zeppelin supported Flink 1.17, while Flink was at 1.20.
- **An island.** Other tools could not easily use the results.

The new way is one shared cluster with the SQL Gateway, and a clean SQL page on the company's portal.

![A live query at Grab, from the page to the rows](images/grab-live.svg)

The first rows now come in about 1 minute instead of 5. A catalog shows Kafka topics as tables, so nobody has to know the format of the messages. And because Grab put its own program in front of the gateway, other tools can use the same door.

> **The idea:** they did not add a feature. They removed some, and more people used the result.

The same post describes how a query becomes a job. The user picks where data comes from and goes to, writes the SQL, and chooses the size. Within 10 minutes the pipeline is in production. The user never sees the Java program that runs it.

## Step 5: the right size (2025)

In one year, the number of Flink applications grew 2.5 times. Many users did not know how much CPU to ask for, so they asked for too much.

The first answer was scaling by itself: when the job is behind, add more. This caused a surprise. **To change the size, Flink has to restart the job.** After the restart, the job must catch up with what it missed, so it looks even busier, so it is scaled again, and restarts again. Grab shows a case with 6 restarts in 30 minutes.

The better answer was to look ahead. The load follows the hours of the day, so a model predicts it, and the CPU is set *before* the rush. On average this saved more than 35% of the cloud cost of those applications.

## Step 6: try it on real data first (2026)

A test system never has the real load or the real odd messages. When a new version failed in production, the old one came back by itself, but the application was down for about 10 minutes.

With **shadow testing**, the new version first runs *beside* the old one, for an hour by default. It reads the same real messages, and writes to a separate place. Only when it is stable does the user continue with the real deployment.

## Step 7: data into the lake with a few clicks (2026)

To bring a MySQL table into the data lake, a team at Grab once had to set up several systems, and needed days. With Flink reading the change log of the database directly, there are 2 parts to look after instead of 4. Setting up now takes about 3 minutes for MySQL and about 6 for Kafka. More pipelines were added in the last year than in the five years before.

## Grab and Iceberg (July 2026)

Grab's lake was mostly made of **Hive** tables. In July 2026 it wrote about its move to Iceberg, now the default for its batch and ingestion platforms. The reasons will sound familiar in the next chapter: slow planning, tables with thousands of tiny files, no simple way to update a row.

Three of its results:

- A query on a busy navigation table went from 70 seconds to 6, after the rows were sorted in a smarter way.
- The daily cost of storage requests for one table fell by up to 95%.
- One dataset needed about half of the computers.

They did not convert everything at once. The most valuable tables went first.

## What the posts do not say

The posts we read do not describe batch jobs on Flink with schedules, or jobs written in Python. That does not mean Grab has none. For these parts, our platform had to find its own way.

## What to remember

1. Start with SQL and one shared door.
2. Save, stop, start, check, and go back if needed.
3. A size that changes too often is worse than one that is a little too big.
4. Test with real data, but write somewhere else.
5. Take away what people do not use.
