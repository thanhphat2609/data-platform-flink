#!/usr/bin/env bash
# Tests of the API. They need Postgres: set DPF_TEST_DATABASE_URL, or a container is started for them.
set -euo pipefail
cd "$(dirname "$0")/../apps/api"

if [[ -z "${DPF_TEST_DATABASE_URL:-}" ]]; then
  container=$(docker run -d --rm -e POSTGRES_USER=dpf -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1::5432 \
    postgres:16-alpine)
  trap 'docker stop "$container" >/dev/null' EXIT
  until docker exec "$container" pg_isready -q -h 127.0.0.1 -U dpf; do sleep 0.5; done
  address=$(docker port "$container" 5432)
  export DPF_TEST_DATABASE_URL="postgresql+psycopg://dpf@$address/dpf"
fi
uv run pytest -q "$@"
