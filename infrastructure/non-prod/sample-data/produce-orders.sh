#!/usr/bin/env bash
# Fills the Kafka topic "orders" with made-up food orders, all the time.
set -euo pipefail

readonly BIN=/opt/kafka/bin
readonly BROKER=kafka:9092
readonly TOPIC=orders
readonly FIELDS='"order_id":%d,"customer_id":%d,"city":"%s","status":"%s","amount":%.2f,"order_time":"%s"'
readonly FORMAT="{$FIELDS}"

"$BIN/kafka-topics.sh" --bootstrap-server "$BROKER" --create --if-not-exists --topic "$TOPIC" --partitions 4

orders() {
  local n=0
  while true; do
    awk -v format="$FORMAT\\n" -v seed="$RANDOM$RANDOM" -v first="$n" -v rows="$ORDERS_PER_SECOND" \
      -v at="$(date -u +%Y-%m-%dT%H:%M:%SZ)" '
      function pick(list) { return list[int(rand() * 4) + 1] }
      BEGIN {
        srand(seed)
        split("hanoi danang hcmc cantho", city)
        split("pending paid delivered cancelled", status)
        for (i = 0; i < rows; i++)
          printf format, first + i, rand() * 500, pick(city), pick(status), 2 + rand() * 48, at
      }'
    n=$((n + ORDERS_PER_SECOND))
    sleep 1
  done
}

orders | "$BIN/kafka-console-producer.sh" --bootstrap-server "$BROKER" --topic "$TOPIC"
