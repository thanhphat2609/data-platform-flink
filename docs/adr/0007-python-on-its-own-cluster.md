# 0007 Python on a cluster of its own, started by a runner

**Status:** accepted

## Context

Python in Flink runs the code of users: in processes beside each TaskManager, and once on the machine that starts the job. The SQL Gateway cannot start a whole job in Python. One heavy or broken function must not slow down the SQL jobs of other teams.

## Decision

- A third cluster, **python**, runs every job that has Python in it: SQL that calls a function, and whole jobs in Python. Plain SQL stays on **jobs**.
- It has no SQL Gateway. A small container, the **runner**, checks, plans and starts its jobs with PyFlink. Each piece of work is a new process with a time limit. The container has its own network address, so it cannot reach the platform's database; it has a limit of memory and no extra rights.
- A function is a file with one PyFlink function, and has versions. A version of a job keeps the versions of its functions, so nothing changes in a running job when somebody edits a function.
- A whole job is a function `job(t_env)` that returns one table. The platform writes it to the table that the user chose. So deploying, saved state, going back and reviews are the same as with SQL.
- Libraries are those of the image, pinned by checksum. Users cannot install their own.

Saved state is in shared storage, so a job can move from one cluster to the other when it starts or stops using Python.

## Consequences

- Each worker has one more TaskManager, and that one needs more memory than Flink is told about: Python runs outside Java.
- **Python can do what its container can.** It can read the storage key and the passwords in table definitions, and reach the network. So it is for people you trust, and reviews stay on. An editor who tries a function runs it in the runner before any review.
- Worksheets cannot call functions, because the live cluster has no Python running.
- Another library means a change in `infrastructure/flink/requirements.txt` and a new image.
