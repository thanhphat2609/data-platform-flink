# 0004 SQL first, PyFlink later

**Status:** accepted

## Context

Users write SQL or Python. Flink's SQL Gateway takes SQL over HTTP, checks it and starts it. PyFlink does not go through the gateway: it needs `flink run`, a Python version that fits, its own packages, and an image with all of that. It also runs a user's code on the workers.

## Decision

Tables, live queries and the first jobs are SQL, through the SQL Gateway. PyFlink comes in milestone 5, with its own image and its own cluster: first Python functions used in SQL, then full Python jobs.

## Consequences

- One simple way in for most work.
- How Python was built in milestone 5: [decision 0007](0007-python-on-its-own-cluster.md).
- The gateway forgets a user's tables when the session ends. The platform must save them and load them again (milestone 1).
