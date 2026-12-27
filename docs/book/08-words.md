# Words

**API**: the program behind the web page. It checks and does what the page asks for.

**Batch job**: a job that reads data, computes, and ends. Often started by a schedule.

**Catalog**: the place that knows which tables exist, and which version of each is the newest.

**Checkpoint**: a copy of a job's state that Flink makes by itself, to survive a crash.

**Cluster**: several programs or machines that work together as one.

**Data lake**: a large, cheap store of files, in which tables live.

**Iceberg**: a way to describe a table as a list of files, so that changes are safe.

**JobManager**: the part of Flink that plans the work.

**Kafka**: a system that takes messages, keeps them for some time in order, and hands them to many readers.

**Merge (compaction)**: writing many small files again as a few large ones.

**Orphan file**: a file in the lake that no version of any table knows.

**Parallelism**: into how many equal pieces a job is split.

**Savepoint**: a copy of a job's state that somebody asks for, usually before a change.

**Shadow testing**: running a new version beside the old one, on the same real data, without using its results.

**Slot**: a place on a TaskManager for a piece of a job.

**Snapshot**: one version of an Iceberg table, the complete list of its files at one moment.

**SQL Gateway**: the door of Flink that takes SQL over HTTP.

**State**: what a streaming job has to remember.

**Streaming job**: a job that never ends, because its input never ends.

**TaskManager**: the part of Flink that does the work.

**Topic**: a named line of messages in Kafka.
