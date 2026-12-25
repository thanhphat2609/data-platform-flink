#!/usr/bin/env bash
# Creates the bucket for Flink's state. Safe to run again.
set -euo pipefail

for _ in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -X PUT "$BUCKET_URL" \
    --aws-sigv4 aws:amz:us-east-1:s3 -u "$ACCESS" || true)
  case "$code" in
    200 | 409) echo "Bucket ready ($code)"; exit 0 ;;
  esac
  sleep 1
done
echo "Could not create $BUCKET_URL (last answer: $code)" >&2
exit 1
