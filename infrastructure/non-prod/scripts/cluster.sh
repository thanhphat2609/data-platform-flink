#!/usr/bin/env bash
# The local cluster: a master and workers as separate Compose projects, so each acts like a machine of its own.
set -euo pipefail
cd "$(dirname "$0")/../.."

readonly ENV_FILE=non-prod/cluster.env
readonly NETWORK=flink-platform

usage() {
  cat <<'TEXT'
Usage: cluster.sh <command>
  up                 build the images, start sample services, the master and workers 1 and 2
  down               stop everything and delete the local data
  status             list the containers
  worker-up <n>      start worker n (this is how the platform scales)
  worker-down <n>    stop worker n
  sql                open a SQL prompt on the live cluster, with the table "orders" ready
TEXT
}

services() { docker compose --env-file "$ENV_FILE" -p flink-services -f non-prod/services.yml "$@"; }
master() {
  docker compose --env-file "$ENV_FILE" -p flink-master -f master/docker-compose.yml -f non-prod/master-ports.yml "$@"
}
worker() {
  local n=$1
  shift
  WORKER_HOST="worker-$n" docker compose --env-file "$ENV_FILE" -p "flink-worker-$n" -f worker/docker-compose.yml "$@"
}

require_number() {
  [[ "${1:-}" =~ ^[1-9][0-9]*$ ]] || { usage >&2; exit 2; }
}

running_workers() {
  docker ps -a --filter label=com.docker.compose.service=taskmanager-jobs \
    --format '{{.Label "com.docker.compose.project"}}' | sed -n 's/^flink-worker-//p'
}

# Runs the given commands at the same time and fails if one of them fails.
together() {
  local command pid pids=()
  for command in "$@"; do
    $command &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid"; done
}

# Quiet when it works. When it fails, once more with every line, to see why.
build() { docker build -q "$@" || docker build --progress=plain "$@"; }

build_flink() {
  build -t data-platform-flink:dev flink
  build -t data-platform-flink-runner:dev --build-arg FLINK_IMAGE=data-platform-flink:dev ../apps/runner
}

up() {
  together build_flink \
    "build -t data-platform-flink-api:dev ../apps/api" \
    "build -t data-platform-flink-web:dev ../apps/web"
  docker network inspect "$NETWORK" >/dev/null 2>&1 || docker network create "$NETWORK" >/dev/null
  together "services up -d --wait storage" "master up -d --wait zookeeper"
  services run --rm storage-buckets
  together "services up -d --wait kafka sample-orders mysql" "master up -d --wait" "worker 1 up -d" "worker 2 up -d"
  echo "Open http://localhost:8080 and sign in with admin@example.com and local-only-password"
}

down() {
  local n
  for n in $(running_workers); do worker "$n" down; done
  master down -v
  services down -v
  docker network rm "$NETWORK" >/dev/null 2>&1 || true
}

status() {
  local project='{{.Label "com.docker.compose.project"}}' service='{{.Label "com.docker.compose.service"}}'
  docker ps -a --format "$project $service {{.Status}}" | grep '^flink-' | sort |
    awk '{ printf "%-16s %-18s", $1, $2; $1 = $2 = ""; print }'
}

sql() {
  docker cp -q non-prod/sample-data/orders.sql flink-master-gateway-live-1:/tmp/orders.sql
  docker exec -it flink-master-gateway-live-1 \
    /opt/flink/bin/sql-client.sh gateway -e localhost:8083 -i /tmp/orders.sql
}

case "${1:-}" in
  up) up ;;
  down) down ;;
  status) status ;;
  worker-up) require_number "${2:-}" && worker "$2" up -d ;;
  worker-down) require_number "${2:-}" && worker "$2" down ;;
  sql) sql ;;
  *) usage >&2; exit 2 ;;
esac
