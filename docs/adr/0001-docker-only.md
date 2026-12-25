# 0001 Docker only, no Kubernetes

**Status:** accepted

## Context

Most Flink platforms run on Kubernetes, with an operator that starts and heals jobs. This platform is for a small team with a few VMs. Kubernetes would be one more system to learn and to run.

## Decision

Docker Compose on every machine. One master, and workers that join by themselves. To scale, start the worker file on one more machine. Real VMs come last (milestone 9); until then one computer plays all machines, with the same files.

## Consequences

- Easy to understand, and the same everywhere.
- ZooKeeper is needed, so that jobs come back after a JobManager restarts. On Kubernetes, Kubernetes itself can do that.
- Nothing adds or removes machines by itself. A person does.
- One master: when that machine is lost, jobs wait until it is back.
