# Postgres vs ClickHouse benchmark setup

This repository now includes Docker-based loaders for `trades.csv` into both PostgreSQL and ClickHouse.

The main purpose is to investigate the performance difference between PostgreSQL and ClickHouse for OLAP queries on large datasets. Background, Postgres is a row-based SQL database while ClickHouse is a column-based OLAP database. Both are open-sourced.

## 0) Generating trades.csv

`trades.csv` is a simulated series of trades used by both databases. It is designed to look like real equity trading data at a trading firm (fills + cancellations) with market effects. The starting and default size is 1 million transactions, with options to generate more transactions.


Generate it:

```bash
uv sync
uv run python synthetic_trade_ledger.py --output trades.csv --rows 1000000 --seed 42
```

Other options:

```bash
# custom date range (inclusive, trading-day filtered)
uv run python synthetic_trade_ledger.py --output trades.csv --rows 2000000 --start-date 2024-01-01 --end-date 2025-12-31

# parquet alternative (default output format if --output is omitted)
uv run python synthetic_trade_ledger.py --output trades.parquet
```

Output:
`trade_id, timestamp, symbol, trader_id, desk, strategy, side, quantity, price, notional, currency, pnl, venue, order_type, latency_us, is_cancelled, counterparty_id`.


Factors modelled:

- **Zipf sampling** representing the phenonmenon that heavyweights are often over-represented in trading.
- **Market-hours + holiday filtering** (US business days minus 10 major observed market holidays) and timestamps mapped to 09:30-16:00.
- **U-shaped intraday timing**  representing a larger trading volume at start of the day and end of the day, while the middle of the has lower trading volume.
- **GBM mid-prices + tiered spreads** using per-symbol daily GBM paths, bid-ask spread which are grouped into 3 tiers (for realism)
- **Pareto size tails with tier-3 clip constraints** representing the fact that most trades have small volumes, however 
- **Desk/trader style** Different traders have different characteristics, such as trader activity multipliers, directional bias, and preferred symbol baskets.
- **Strategy mapping logic** trader strategy is preferred 70% of the time and desk-random only 30%.
- **Different stock exchanges and order-types/**  which represents different latencies when trading at different exchanges and using different order types
- **Cancellation logic with HFT skew** around ~4% overall of all orders are cancelled, 
- **PnL modeling based on USD**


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



## 3) Run side-by-side Streamlit query comparator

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
