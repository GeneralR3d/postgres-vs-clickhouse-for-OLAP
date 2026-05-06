#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f /data/trades.csv ]]; then
  echo "ERROR: /data/trades.csv not found. Mount trades.csv into /data/trades.csv"
  exit 1
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\copy trades FROM '/data/trades.csv' WITH (FORMAT csv, HEADER true, NULL '')
ANALYZE trades;
SQL
