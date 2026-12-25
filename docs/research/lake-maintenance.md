# Looking after the tables of the lake

What we tried before milestone 7, with real Flink 2.2.2, Iceberg 1.12.0 and Polaris 1.9.1. Nothing of it is built yet.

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

## The plan

1. **The API decides when.** The catalog knows the number of files, their size, deleted rows and versions of each table.
   Work starts only when these numbers say that it pays off.
2. **A short job does the work**, started by the runner on the Python cluster. So it takes no slot from the copies, and
   none while there is nothing to do.
3. **Each piece of work is recorded**: the table, what was done, the numbers before and after. A page "Lake" shows it,
   with a button to do it now.
4. **Old versions stay 48 hours**, and unused files at least 3 days. A backup that is brought back needs the files that
   the tables had at that time, so an older backup cannot bring the lake back.

## How the job is started

Iceberg's own `TableMaintenance` never ends and keeps a slot. We use its parts for one round, from Python through `py4j`:

- Make one with `RewriteDataFiles.builder()`, `ExpireSnapshots.builder()` or `DeleteOrphanFiles.builder()`.
- Call its method `append` with 8 arguments. It is not public, so this needs reflection, and a test for each new Iceberg.
- Its input is a stream of one `Trigger.create(now, 0)`.

Three things went wrong first:

- **Call `open()` on the `TableLoader`** before `append`. Without it, removing versions fails with "catalog is null".
- **The trigger needs a time.** Without it, removing unused files starts again for ever. A window over the whole stream
  (`GlobalWindows.createWithEndOfStreamTrigger()`) gives it one.
- **A job that failed inside says FINISHED.** The error is only in the log, as `TaskResult{success=false}`. Compare the
  numbers of the table before and after.
