# Postgres vs ClickHouse benchmark setup

This repository now includes Docker-based loaders for `trades.csv` into both PostgreSQL and ClickHouse.

## Files added

- `docker-compose.yml`
- `docker/postgres/Dockerfile`
- `docker/postgres/init/01_create_table.sql`
- `docker/postgres/init/02_load_data.sh`
- `docker/clickhouse/Dockerfile`
- `docker/clickhouse/init/01_create_table.sql`
- `docker/clickhouse/init/02_load_data.sh`
- `benchmarks/postgres_queries.sql`
- `benchmarks/clickhouse_queries.sql`

## 1) Build and start both databases

```bash
docker compose up --build -d
```

Both containers load `./trades.csv` on first initialization.

## 2) Confirm row counts

```bash
docker exec -it trades-postgres psql -U postgres -d trades -c "SELECT count(*) FROM trades;"
docker exec -it trades-clickhouse clickhouse-client --query "SELECT count(*) FROM trades.trades"
```

## 3) Run benchmark query sets

PostgreSQL:
```bash
cat benchmarks/postgres_queries.sql | docker exec -i trades-postgres psql -U postgres -d trades
```

ClickHouse:
```bash
cat benchmarks/clickhouse_queries.sql | docker exec -i trades-clickhouse clickhouse-client --multiquery
```

## 4) Run side-by-side Streamlit query comparator

```bash
uv sync
uv run streamlit run streamlit_dashboard.py
```

The dashboard runs the same SQL text against both databases concurrently, streams terminal output side by side, and shows elapsed time for quick access-time comparisons.

## Notes

- If containers were initialized before `trades.csv` was mounted/available, reset volumes and re-init:
  ```bash
  docker compose down -v
  docker compose up --build -d
  ```
- PostgreSQL benchmark can be made fairer by disabling parallel query (`SET max_parallel_workers_per_gather = 0;`) if you want strict single-query-core comparisons.
