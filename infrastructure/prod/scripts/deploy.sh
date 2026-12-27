#!/usr/bin/env bash
# Puts this version of the platform on the real machines. Runs on the master, and reaches the Docker of each worker
# over SSH, so no file and no setting is copied to them. Safe to run again: only what changed is restarted.
set -euo pipefail
cd "$(dirname "$0")/../.."
export COMPOSE_PROGRESS=quiet

usage() {
  cat <<'TEXT'
Usage: deploy.sh [status]
Needs these settings in the environment:
  MASTER_HOST        private address of the master
  WORKER_HOSTS       private addresses of the workers, with spaces between them
  STORAGE_ACCOUNT, STORAGE_KEY
  DATABASE_PASSWORD, SECRET_KEY, LAKE_SECRET, ADMIN_EMAIL, ADMIN_PASSWORD
TEXT
}

for name in MASTER_HOST WORKER_HOSTS STORAGE_ACCOUNT STORAGE_KEY DATABASE_PASSWORD SECRET_KEY LAKE_SECRET \
  ADMIN_EMAIL ADMIN_PASSWORD; do
  [[ -n "${!name:-}" ]] || { echo "$name is not set" >&2; usage >&2; exit 2; }
  export "${name?}"
done
read -ra WORKERS <<<"$WORKER_HOSTS"
# The first worker also runs the sample Kafka and MySQL.
export SAMPLE_HOST=${WORKERS[0]}
readonly WORKERS SAMPLE_HOST

on() { DOCKER_HOST="ssh://$1" "${@:2}"; }
compose() { docker compose --env-file prod/cluster.env "$@"; }
master() { compose -p flink-master -f master/docker-compose.yml -f prod/master.yml "$@"; }
worker() {
  WORKER_HOST=$1 on "$1" compose -p flink-worker -f worker/docker-compose.yml -f prod/worker.yml "${@:2}"
}
samples() { on "$SAMPLE_HOST" compose -p flink-samples -f non-prod/services.yml -f prod/samples.yml "$@"; }

build() {
  docker build -q -t data-platform-flink:prod flink
  docker build -q -t data-platform-flink-runner:prod --build-arg FLINK_IMAGE=data-platform-flink:prod ../apps/runner
  docker build -q -t data-platform-flink-api:prod ../apps/api
  docker build -q -t data-platform-flink-web:prod ../apps/web
}

# Every machine runs the same Flink image, so the workers get the one that was built here.
send_image() {
  local image=data-platform-flink:prod
  [[ "$(docker image inspect -f '{{.Id}}' $image)" != "$(on "$1" docker image inspect -f '{{.Id}}' $image 2>&1)" ]] ||
    return 0
  docker save $image | on "$1" docker load -q
}

network() {
  "$@" docker network inspect flink-platform >/dev/null 2>&1 || "$@" docker network create flink-platform >/dev/null
}

start_worker() {
  send_image "$1"
  worker "$1" up -d --remove-orphans
}

# The files that the samples mount must be on that machine, at the same place.
start_samples() {
  # shellcheck disable=SC2029 # it is this folder's name that the other machine needs
  tar c non-prod/sample-data | ssh "$SAMPLE_HOST" "mkdir -p '$PWD' && tar x -C '$PWD'"
  samples up -d --wait kafka sample-orders mysql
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

deploy() {
  local host
  build
  network env
  for host in "${WORKERS[@]}"; do network on "$host"; done
  together "${WORKERS[@]/#/start_worker }" start_samples "master up -d --wait --remove-orphans"
  status
}

status() {
  local host
  master ps --format 'table {{.Service}}\t{{.Status}}'
  for host in "${WORKERS[@]}"; do
    echo "--- $host"
    on "$host" docker ps --format 'table {{.Names}}\t{{.Status}}'
  done
}

case "${1:-deploy}" in
  deploy) deploy ;;
  status) status ;;
  *) usage >&2; exit 2 ;;
esac
