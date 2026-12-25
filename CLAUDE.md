# Data Platform Flink

A self-service platform for Apache Flink on Docker: live SQL, streaming and batch jobs. One master machine, and as many workers as needed.

- Read `docs/architecture/codemap.md` before working in an area you do not know, and `docs/roadmap.md` for what comes next.
- **Every change updates the docs and keeps the structure.** In the same pull request: the codemap line of each new, moved or removed file; the page in `docs/` that describes the behaviour; `docs/roadmap.md` when a milestone moves; the Mermaid diagram in `README.md` and `docs/architecture/overview.md` (the same diagram) when parts or data flow change; the pictures in `docs/images/` when the look changes. A decision that is costly to change gets a record in `docs/adr/`.
- **Small files** (CI: `scripts/check_structure.py`): lines at most 120 characters, code files at most 300 lines, tests at most 400. Split by what the parts do. Run `make lint`.
- **Docker only**, no Kubernetes. A worker needs only its own name and the master's address. No address, size or password is written in `infrastructure/master` or `infrastructure/worker`: they are settings.
- **State never lives on a worker's disk.** Checkpoints and savepoints go to shared storage, so any worker can take over a job.
- The browser talks to the API only, and the API writes every `CREATE TABLE` itself. A query, live or in a job, is one `SELECT`, checked by `apps/api/app/flink/statements.py`.
- A deployment never loses state: save, stop, start, check, and go back if it fails (`apps/api/app/jobs/deployer.py`). A version of a job never changes; an edit makes a new one.
- The look follows `docs/design/design-system.md`. No dead code: an unused class, token or import fails `make lint`.
- Live queries and jobs run on different clusters. A user's query must not be able to slow down or stop a job.
- The live cluster has no checkpoint interval: with one, rows reach the user only after each checkpoint.
- Every machine runs the same Flink image. Downloads in it are pinned by version and checksum.
- SQL first. Do not add notebooks, Java jobs or more engines without asking.
- No secrets in code, logs or commits. The passwords in `infrastructure/non-prod` are for one computer only; every port there is open on `127.0.0.1` only.
- Say what is not tested (real VMs, Azure). Write docs in plain words; many readers do not have English as their first language.
- Milestones are built one at a time, when the owner says so, each with its own green pull request.
