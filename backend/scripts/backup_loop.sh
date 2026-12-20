#!/bin/sh
set -eu

interval="${BACKUP_INTERVAL_SECONDS:-86400}"

while true; do
  if ! python -m app.cli backup-run; then
    echo "Backup run failed. Check the API logs for details." >&2
  fi

  sleep "$interval"
done
