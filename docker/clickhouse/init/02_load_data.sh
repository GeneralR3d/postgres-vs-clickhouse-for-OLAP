#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f /data/trades.csv ]]; then
  echo "ERROR: /data/trades.csv not found. Mount trades.csv into /data/trades.csv"
  exit 1
fi

clickhouse-client --query "INSERT INTO trades.trades FORMAT CSVWithNames" < /data/trades.csv
