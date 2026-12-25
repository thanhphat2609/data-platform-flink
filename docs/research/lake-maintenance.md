# Looking after the tables of the lake

What we tried before and during milestone 7, with real Flink 2.2.2, Iceberg 1.12.0 and Polaris 1.9.1.

## Why

A copy writes new files at every checkpoint, twice a minute: up to 2,880 versions of a table in a day. Many small files
make reading slow. Files of old versions are never deleted by themselves.

## What we measured

| Work | Before | After |
| --- | --- | --- |
| Merge, table without a key | 52 files | 1 file, in 3 seconds |
| Merge, table with a key | 49,730 stored rows | 29 stored rows. Readers saw the same 4 rows all the time |
| Remove old versions | 34 versions | 2 versions, and their files were gone |
| Remove files that no version names | 1 lost file put there by hand | gone, and no other file was deleted |

The copy went on writing during all of it. All storage was a local stand-in for S3.

How it works now: [its files are looked after](../guides/ingestion.md#its-files-are-looked-after).

## How the job is started

Iceberg's own `TableMaintenance` never ends and keeps a slot. We use its parts for one round, from Python through `py4j` (`apps/runner/lake.py`):

- Make one with `RewriteDataFiles.builder()`, `ExpireSnapshots.builder()` or `DeleteOrphanFiles.builder()`.
- Call its method `append` with 8 arguments. It is not public, so this needs reflection. **Test it again with each new Iceberg.**
- Its input is a stream of one `Trigger.create(now, 0)`.

## What went wrong first

- **The time of the order decides what is old.** We first gave it a time with a window over the whole stream. That time is the end of all times, so *every* version and *every* file was old enough to delete. Now it is Iceberg's own `PunctuatedWatermarkStrategy`, and a test checks that young versions stay.
- **Call `open()` on the `TableLoader`** before `append`. Without it, removing versions fails with "catalog is null".
- **A job that failed inside says FINISHED.** The truth is in the log of the worker only, and in other words for each kind of work.
- **The log has the id of the job only when the source runs apart** (`disableChaining`).
- **Deleting files failed from the second job on**, with "closed classloader": Iceberg keeps its threads from one job to the next. The setting `classloader.check-leaked-classloader: false` helps.
- **A job that reads a table row by row stops** when the version it stands at is removed. So versions stay for two days.
