CREATE DATABASE IF NOT EXISTS trades;

CREATE TABLE IF NOT EXISTS trades.trades (
  trade_id UUID,
  timestamp DateTime64(6),
  symbol LowCardinality(String),
  trader_id LowCardinality(String),
  desk LowCardinality(String),
  strategy LowCardinality(String),
  side LowCardinality(String),
  quantity Int64,
  price Float64,
  notional Nullable(Float64),
  currency LowCardinality(String),
  pnl Nullable(Float64),
  venue LowCardinality(String),
  order_type LowCardinality(String),
  latency_us Int32,
  is_cancelled Bool,
  counterparty_id LowCardinality(String)
)
ENGINE = MergeTree
ORDER BY (symbol, timestamp, trader_id);
