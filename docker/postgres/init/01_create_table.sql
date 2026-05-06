CREATE TABLE IF NOT EXISTS trades (
  trade_id UUID NOT NULL,
  timestamp TIMESTAMP(6) NOT NULL,
  symbol TEXT NOT NULL,
  trader_id TEXT NOT NULL,
  desk TEXT NOT NULL,
  strategy TEXT NOT NULL,
  side TEXT NOT NULL,
  quantity BIGINT NOT NULL,
  price DOUBLE PRECISION NOT NULL,
  notional DOUBLE PRECISION NULL,
  currency TEXT NOT NULL,
  pnl DOUBLE PRECISION NULL,
  venue TEXT NOT NULL,
  order_type TEXT NOT NULL,
  latency_us INTEGER NOT NULL,
  is_cancelled BOOLEAN NOT NULL,
  counterparty_id TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_trades_symbol_ts ON trades (symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_trades_desk_ts ON trades (desk, timestamp);
CREATE INDEX IF NOT EXISTS idx_trades_ts ON trades (timestamp);
