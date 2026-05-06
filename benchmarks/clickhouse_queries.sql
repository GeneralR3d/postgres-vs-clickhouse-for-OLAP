SELECT count(*) AS total_rows FROM trades.trades;

SELECT
  desk,
  avg(pnl) AS avg_pnl,
  quantileExact(0.5)(pnl) AS median_pnl
FROM trades.trades
WHERE pnl IS NOT NULL
GROUP BY desk
ORDER BY desk;

SELECT
  symbol,
  toDate(timestamp) AS d,
  sum(notional) AS daily_notional
FROM trades.trades
WHERE notional IS NOT NULL
GROUP BY symbol, d
ORDER BY daily_notional DESC
LIMIT 20;

SELECT
  venue,
  order_type,
  quantileExact(0.99)(latency_us) AS p99_latency_us
FROM trades.trades
GROUP BY venue, order_type
ORDER BY p99_latency_us DESC;

SELECT
  toStartOfHour(timestamp) AS hour_bucket,
  sum(quantity) AS shares
FROM trades.trades
GROUP BY hour_bucket
ORDER BY hour_bucket;
