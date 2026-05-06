\timing on

SELECT count(*) AS total_rows FROM trades;

SELECT desk, avg(pnl) AS avg_pnl, percentile_cont(0.5) WITHIN GROUP (ORDER BY pnl) AS median_pnl
FROM trades
WHERE pnl IS NOT NULL
GROUP BY desk
ORDER BY desk;

SELECT symbol, date_trunc('day', timestamp) AS d, sum(notional) AS daily_notional
FROM trades
WHERE notional IS NOT NULL
GROUP BY symbol, d
ORDER BY daily_notional DESC
LIMIT 20;

SELECT
  venue,
  order_type,
  percentile_cont(0.99) WITHIN GROUP (ORDER BY latency_us) AS p99_latency_us
FROM trades
GROUP BY venue, order_type
ORDER BY p99_latency_us DESC;

SELECT
  date_trunc('hour', timestamp) AS hour_bucket,
  sum(quantity) AS shares
FROM trades
GROUP BY hour_bucket
ORDER BY hour_bucket;
