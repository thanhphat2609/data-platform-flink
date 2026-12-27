# 4. What Netflix does with Iceberg

> **How sure is this?** We could not open Netflix's own pages. This chapter comes from search extracts of their posts and talks, and from articles by others. Where only others report a number, it says "reported".

## A table is a promise

A data lake is a very large, cheap store of files. A **table** in a lake is therefore only a promise: "these 4,000 files together are the table *orders*".

For years, **Hive** kept this promise in a simple way: a table is a folder. Every file in the folder belongs to the table.

It works until the table is big and many people use it:

- To plan a query, the engine must first list the folders. With very many of them, this alone takes long.
- Two jobs write at the same time. A third one reads, and sees half of each.
- To correct one row, you replace files by hand, and hope that nobody is reading them.

Ryan Blue, who started Iceberg at Netflix together with Dan Weeks, later said about the time with Hive: "we didn't have that correctness guarantee."

## Iceberg's answer: a list, not a folder

Iceberg turns the idea around. A table is no longer a folder. **A table is a list of files**, and each change writes a new list.

![The catalog points to the newest version, and each version is a list of files](images/iceberg.svg)

Read the picture from the top:

1. The **catalog** knows one thing about each table: where its newest version is.
2. A version is called a **snapshot**. It is the complete list of files at one moment.
3. The **data files** never change. A correction writes new files, and a new list.

To save a change, a job writes its files first. Nobody sees them yet. Then it asks the catalog to point to the new list. This is one small step: it happens, or it does not.

A lot follows from this:

- A reader sees the old table or the new one, never half of both.
- You can look at the table as it was yesterday, because yesterday's list is still there.
- No folder has to be listed. The files are already in the list, with the smallest and largest values in each, so many can be skipped.
- Columns can be added or renamed without writing the files again.

Netflix gave Iceberg to the Apache Software Foundation in November 2018. In 2020 it became a top-level project there. Today many engines read and write it, and Flink is one of them.

## Moving everything

At a conference in 2023, Netflix engineers described the move of their whole warehouse from Hive to Iceberg only. The warehouse is at *exabyte* scale: an exabyte is a million terabytes. About 1.5 million tables are reported.

Nobody can ask the owners of so many tables to rewrite them. So tools did it. The reported steps for a table are: check it, tell its owner, move it, keep a Hive copy up to date for some time, and go back if something is wrong.

You have seen this pattern in the last chapter. It is the safe deployment again, only for tables.

## One catalog

If every tool has its own list of tables, the tools disagree. So there is one central catalog, and every engine asks it. Netflix built its own and called it **Polaris**. There is also an open project called *Apache Polaris*. It seems to be a different program with the same name.

## The new problem: nobody cleans up

Iceberg's strength brings work with it. If nothing is ever changed in place, things pile up:

- A streaming job that saves twice a minute makes up to 2,880 versions a day.
- Each save adds small files. A query then opens ten thousand files to read what would fit into ten.
- Old versions keep old files alive, and storage costs money.
- A job that crashes leaves files that no list knows.

The usual advice is "run a cleanup every night". Netflix found something better.

## Services that look after tables

At Netflix, this is not the user's work. Services do it in the background.

![A write is an event, and services decide what the table needs](images/services.svg)

- **Autotune** merges small files into large ones.
- **AutoOptimize** decides *whether* that is worth it.
- **Janitors** remove old versions, and files that no table uses.

The three rules of AutoOptimize are the most useful part of the story:

1. **Just in time.** Act when a table has changed, not when the clock says so.
2. **Only if it is worth it.** Merging costs computers, too. A table that nobody reads can stay untidy.
3. **As little as possible.** Do not rewrite the whole table because of one bad corner.

Netflix's post reports 80% fewer files. Reported by others: about 70% less computing than with the merge system before it, and queries about 60% faster.

> **The idea:** "clean everything every night" is easy to build and wasteful to run. "Look, decide, then do the least" is more work once, and less work for ever.

## Flink and Iceberg together

Netflix uses Flink, too. Its platform **Data Mesh** moves data from databases and Kafka to other places, and Iceberg tables are one of them. Users can write streaming steps in SQL, and see mistakes and example rows while they type.

Another post is about data that arrives late. An order from Monday may come in on Wednesday. The usual fix is to compute the last few days again, every day, to be safe. Most of this work is for nothing. Because each Iceberg version knows which files are new, a job can read only what has really changed.

## What to remember

1. A table is a list of files, and a change is a new list.
2. One catalog for everybody.
3. Every table needs care. Plan for that on the first day.
4. Look at the numbers first, then do as little as possible.
5. Move a large thing in small steps, with a way back.
