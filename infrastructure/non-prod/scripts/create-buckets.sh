#!/usr/bin/env bash
# Creates the buckets that it is told. Safe to run again.
set -euo pipefail

create() {
  local code
  for _ in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' -X PUT "$STORAGE_URL/$1" \
      --aws-sigv4 aws:amz:us-east-1:s3 -u "$ACCESS" || true)
    case "$code" in
      200 | 409) echo "Bucket $1 ready ($code)"; return ;;
    esac
    sleep 1
  done
  echo "Could not create $STORAGE_URL/$1 (last answer: $code)" >&2
  exit 1
}

for name in "$@"; do create "$name"; done
