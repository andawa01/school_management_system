#!/bin/sh
set -eu

if [ -z "${BACKUP_DB_PASSWORD:-}" ]; then
  echo "BACKUP_DB_PASSWORD is not set. Skipping backup role creation."
  exit 0
fi

escaped_password=$(printf '%s' "${BACKUP_DB_PASSWORD}" | sed "s/'/''/g")

psql -v ON_ERROR_STOP=1 --username "${POSTGRES_USER}" --dbname "${POSTGRES_DB}" <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'backup_user') THEN
    CREATE ROLE backup_user LOGIN PASSWORD '${escaped_password}';
  ELSE
    ALTER ROLE backup_user WITH LOGIN PASSWORD '${escaped_password}';
  END IF;
END
\$\$;

GRANT CONNECT ON DATABASE "${POSTGRES_DB}" TO backup_user;
GRANT pg_read_all_data TO backup_user;
GRANT USAGE ON SCHEMA public TO backup_user;
SQL
