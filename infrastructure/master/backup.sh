#!/bin/sh
# Backups of the platform's database: people, tables, worksheets, jobs, and which files the lake has.
#
#   backup.sh            one every day (what the container does)
#   backup.sh now        one now
#   backup.sh restore    put the newest one back; or name one: restore platform-20260131-020000.dump
#
# Stop the API and the catalog before a restore: docs/guides/operations.md
# The secret key is not in a backup: without it, saved passwords cannot be unlocked.
set -eu
umask 077
DIR=${BACKUP_DIR:-/backups}

list() { find "$DIR" -name 'platform-*.dump' | sort -r; }

now() {
  file="$DIR/platform-$(date -u +%Y%m%d-%H%M%S).dump"
  # Under another name until it is complete: half a backup must never look like one.
  pg_dump --format=custom --file="$file.part"
  mv "$file.part" "$file"
  echo "Saved $file"
  list | tail -n "+$((KEEP + 1))" | while read -r old; do rm "$old"; done
}

restore() {
  file=${1:+$DIR/$1}
  file=${file:-$(list | head -n 1)}
  [ -f "$file" ] || { echo "There is no backup ${file:-yet}" >&2; exit 1; }
  # All or nothing: when something is wrong, the database stays as it was.
  pg_restore --clean --if-exists --single-transaction --dbname="$PGDATABASE" "$file"
  echo "Restored $file"
}

case ${1:-daily} in
  now) now ;;
  restore) restore "${2:-}" ;;
  daily)
    # Looks at the age of the newest one, so that a restart neither skips a day nor makes one too many.
    while true; do
      [ -n "$(find "$DIR" -name 'platform-*.dump' -mmin -1440)" ] || now || echo "The backup failed" >&2
      sleep 600 &
      wait $!
    done
    ;;
  *) echo "Use: backup.sh [now | restore [file]]" >&2; exit 2 ;;
esac
