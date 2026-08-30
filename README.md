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

Column definitions and generation model:

| Column | Explanation |
|---|---|
| `trade_id` | UUIDv4-like identifier from random hexadecimal components. |
| `timestamp` | Trading-day sample plus U-shaped Beta-mixture intraday microsecond offset, mapped to 09:30-16:00. |
| `symbol` | Symbol sampled from Zipf distribution, optionally overridden by trader preference list. |
| `trader_id` | Trader identifier sampled using lognormal activity-weighted probabilities. |
| `desk` | Desk inherited from selected trader; drives order-type, latency, and PnL regimes. |
| `strategy` | 70% trader-preferred strategy, otherwise random desk-specific strategy. |
| `side` | BUY/SELL Bernoulli draw with trader-specific directional bias. |
| `quantity` | Mixture of truncated Pareto sizes; tier-3 quantities are shrunk and capped. |
| `price` | GBM mid-price plus/minus half spread; spread sampled uniformly within tier bounds. |
| `notional` | Quantity multiplied by price in instrument currency; null for cancelled orders. |
| `currency` | Per-symbol currency sampled categorically and mapped to fixed USD FX rates. |
| `pnl` | USD notional times desk-dependent edge-bps Gaussian/jump model; null if cancelled. |
| `venue` | Venue sampled from tier-conditional categorical probabilities. |
| `order_type` | Desk-conditional categorical draw, then ICEBERG constraints and block-size promotions applied. |
| `latency_us` | Order-type baseline uniform latency with venue effects and HFT speed adjustments. |
| `is_cancelled` | Bernoulli outcome from calibrated additive probability model by order type and desk. |
| `counterparty_id` | Random counterparty code sampled from Faker-generated pool. |

Core simulation laws / math models:

- Geometric Brownian Motion (GBM) for daily and intraday price evolution.
- Zipf law for symbol popularity/frequency.
- Beta-mixture distribution for U-shaped intraday execution timing.
- Truncated Pareto distributions for heavy-tailed order sizes.
- Categorical discrete distributions for venue, order type, strategy, and currency.
- Bernoulli models for side and cancellation outcomes.
- Gaussian + jump mixture model for momentum desk edge/PnL behavior.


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
