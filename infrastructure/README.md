# Infrastructure

| Folder | What it is |
|---|---|
| `flink/` | The image that every Flink process runs |
| `master/` | The master machine, with the web app, the API and their database |
| `worker/` | One worker machine. Start it on more machines to scale |
| `prod/` | Real machines: what they need besides, and the script that puts a new version there |
| `non-prod/` | The local cluster: both of the above on one computer, with Kafka, storage and sample data |

Ports, settings and versions: [docs/infrastructure/overview.md](../docs/infrastructure/overview.md).
