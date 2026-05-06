#!/usr/bin/env python3
"""
Synthetic trade ledger generator for benchmarking.

Dependencies: numpy, pandas, faker
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from faker import Faker


DESKS = [
    "EQ_FLOW",
    "EQ_ARBS",
    "STAT_ARB",
    "MOMENTUM",
    "MARKET_MAKING",
    "INDEX_ARB",
    "RISK_ARB",
    "QUANT_MACRO",
    "HFT_DESK",
    "PRIME_SERVICES",
    "PROGRAM_TRADING",
    "DERIVATIVES_HEDGE",
]

DESK_STRATEGIES: Dict[str, List[str]] = {
    "EQ_FLOW": ["client_facilitation", "risk_transfer"],
    "EQ_ARBS": ["merger_arb", "dual_listed_arb", "stub_arb"],
    "STAT_ARB": ["pairs_trade", "mean_reversion", "cointegration"],
    "MOMENTUM": ["trend_following", "breakout", "momentum_carry"],
    "MARKET_MAKING": ["passive_quote", "skew_management"],
    "INDEX_ARB": ["index_rebalance_arb", "etf_nav_arb", "basis_trade"],
    "RISK_ARB": ["event_driven", "capital_structure_arb", "vol_arb"],
    "QUANT_MACRO": ["cross_asset_rotation", "macro_factor", "rates_equity_link"],
    "HFT_DESK": ["latency_arb", "queue_fade", "micro_momentum"],
    "PRIME_SERVICES": ["financing_optimization", "synthetic_exposure", "inventory_rotation"],
    "PROGRAM_TRADING": ["basket_execution", "vwap", "twap", "is_algo"],
    "DERIVATIVES_HEDGE": ["delta_hedge", "gamma_scalp", "vega_rebalance"],
}

VENUES = ["NYSE", "NASDAQ", "BATS", "IEX", "DARK_POOL_A", "DARK_POOL_B", "CBOE", "ARCA"]
ORDER_TYPES = ["MARKET", "LIMIT", "STOP_LIMIT", "ICEBERG", "PEGGED"]
FX_USD = {"USD": 1.00, "EUR": 1.09, "GBP": 1.27, "CAD": 0.74, "JPY": 0.0067}


@dataclass
class Universe:
    symbols: np.ndarray
    tiers: np.ndarray
    mu: np.ndarray
    sigma: np.ndarray
    base_price: np.ndarray
    spread_lo: np.ndarray
    spread_hi: np.ndarray
    currency_idx: np.ndarray
    zipf_probs: np.ndarray


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic trade ledger data.")
    parser.add_argument("--rows", type=int, default=1_000_000, help="Number of rows to generate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--output", type=str, default="trades.parquet", help="Output file path (.parquet or .csv).")
    parser.add_argument("--start-date", type=str, default=None, help="Start date YYYY-MM-DD.")
    parser.add_argument("--end-date", type=str, default=None, help="End date YYYY-MM-DD.")
    return parser.parse_args()


def default_date_range() -> Tuple[pd.Timestamp, pd.Timestamp]:
    today = pd.Timestamp.today().normalize()
    year = int(today.year)
    start = pd.Timestamp(year=year - 2, month=1, day=1)
    end = pd.Timestamp(year=year - 1, month=12, day=31)
    return start, end


def nth_weekday(year: int, month: int, weekday: int, n: int) -> pd.Timestamp:
    first = pd.Timestamp(year=year, month=month, day=1)
    delta = (weekday - first.weekday()) % 7
    return first + pd.Timedelta(days=delta + 7 * (n - 1))


def last_weekday(year: int, month: int, weekday: int) -> pd.Timestamp:
    last = (pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)).normalize()
    delta = (last.weekday() - weekday) % 7
    return last - pd.Timedelta(days=delta)


def observed_date(d: pd.Timestamp) -> pd.Timestamp:
    if d.weekday() == 5:
        return d - pd.Timedelta(days=1)
    if d.weekday() == 6:
        return d + pd.Timedelta(days=1)
    return d


def easter_date(year: int) -> pd.Timestamp:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return pd.Timestamp(year=year, month=month, day=day)


def us_market_holidays(year: int) -> List[pd.Timestamp]:
    # Exactly 10 per year.
    new_year = observed_date(pd.Timestamp(year=year, month=1, day=1))
    mlk = nth_weekday(year, 1, weekday=0, n=3)  # 3rd Monday Jan
    presidents = nth_weekday(year, 2, weekday=0, n=3)  # 3rd Monday Feb
    good_friday = easter_date(year) - pd.Timedelta(days=2)
    memorial = last_weekday(year, 5, weekday=0)  # Last Monday May
    juneteenth = observed_date(pd.Timestamp(year=year, month=6, day=19))
    independence = observed_date(pd.Timestamp(year=year, month=7, day=4))
    labor = nth_weekday(year, 9, weekday=0, n=1)  # 1st Monday Sep
    thanksgiving = nth_weekday(year, 11, weekday=3, n=4)  # 4th Thu Nov
    christmas = observed_date(pd.Timestamp(year=year, month=12, day=25))
    return [
        new_year,
        mlk,
        presidents,
        good_friday,
        memorial,
        juneteenth,
        independence,
        labor,
        thanksgiving,
        christmas,
    ]


def get_trading_days(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    days = pd.date_range(start=start, end=end, freq="B")
    years = range(start.year, end.year + 1)
    holiday_idx = pd.DatetimeIndex([h for y in years for h in us_market_holidays(y)])
    holiday_idx = holiday_idx[(holiday_idx >= start) & (holiday_idx <= end)]
    return days.difference(holiday_idx)


def build_universe(rng: np.random.Generator) -> Universe:
    tier1 = np.array(["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "BRK.B", "JPM", "LLY"])
    tier2 = np.array(
        [
            "AMD",
            "NFLX",
            "INTC",
            "ADBE",
            "CRM",
            "ORCL",
            "QCOM",
            "UBER",
            "SHOP",
            "PYPL",
            "ABNB",
            "SQ",
            "MU",
            "PANW",
            "SNOW",
            "COIN",
            "PLTR",
            "DELL",
            "TXN",
            "CSCO",
            "BA",
            "GE",
            "PFE",
            "NKE",
            "SBUX",
        ]
    )
    tier3 = np.array([f"SC{i:03d}" for i in range(1, 46)])
    symbols = np.concatenate([tier1, tier2, tier3])

    tiers = np.concatenate(
        [
            np.repeat(1, len(tier1)),
            np.repeat(2, len(tier2)),
            np.repeat(3, len(tier3)),
        ]
    ).astype(np.int8)

    mu = np.select([tiers == 1, tiers == 2, tiers == 3], [0.08, 0.05, 0.02]).astype(np.float64)
    sigma = np.select([tiers == 1, tiers == 2, tiers == 3], [0.20, 0.35, 0.60]).astype(np.float64)

    base_price = np.empty(symbols.size, dtype=np.float64)
    base_price[tiers == 1] = rng.uniform(100.0, 900.0, size=np.sum(tiers == 1))
    base_price[tiers == 2] = rng.uniform(20.0, 150.0, size=np.sum(tiers == 2))
    base_price[tiers == 3] = rng.uniform(1.0, 30.0, size=np.sum(tiers == 3))

    spread_lo = np.select([tiers == 1, tiers == 2, tiers == 3], [0.01, 0.05, 0.25]).astype(np.float64)
    spread_hi = np.select([tiers == 1, tiers == 2, tiers == 3], [0.05, 0.25, 2.00]).astype(np.float64)

    ccy_labels = np.array(list(FX_USD.keys()))
    ccy_probs = np.array([0.86, 0.06, 0.05, 0.02, 0.01], dtype=np.float64)
    currency_idx = rng.choice(np.arange(ccy_labels.size), size=symbols.size, p=ccy_probs)

    ranks = np.arange(1, symbols.size + 1, dtype=np.float64)
    alpha = 1.15
    zipf_probs = 1.0 / np.power(ranks, alpha)
    zipf_probs /= zipf_probs.sum()

    return Universe(
        symbols=symbols,
        tiers=tiers,
        mu=mu,
        sigma=sigma,
        base_price=base_price,
        spread_lo=spread_lo,
        spread_hi=spread_hi,
        currency_idx=currency_idx,
        zipf_probs=zipf_probs,
    )


def desk_trader_counts() -> Dict[str, int]:
    return {
        "EQ_FLOW": 6,
        "EQ_ARBS": 5,
        "STAT_ARB": 5,
        "MOMENTUM": 5,
        "MARKET_MAKING": 6,
        "INDEX_ARB": 4,
        "RISK_ARB": 4,
        "QUANT_MACRO": 4,
        "HFT_DESK": 7,
        "PRIME_SERVICES": 4,
        "PROGRAM_TRADING": 6,
        "DERIVATIVES_HEDGE": 4,
    }


def build_traders(rng: np.random.Generator, seed: int, n_symbols: int) -> Dict[str, np.ndarray]:
    fake = Faker()
    Faker.seed(seed)

    counts = desk_trader_counts()
    trader_ids: List[str] = []
    trader_desks: List[str] = []
    pref_strategy: List[str] = []

    for desk in DESKS:
        for _ in range(counts[desk]):
            tid = f"TRDR_{fake.unique.bothify(text='??###').upper()}"
            trader_ids.append(tid)
            trader_desks.append(desk)
            strat_list = DESK_STRATEGIES[desk]
            pref_strategy.append(strat_list[rng.integers(0, len(strat_list))])

    trader_ids_arr = np.array(trader_ids, dtype=object)
    desk_arr = np.array(trader_desks, dtype=object)
    pref_strategy_arr = np.array(pref_strategy, dtype=object)
    n_traders = trader_ids_arr.size

    pref_len = rng.integers(5, 16, size=n_traders)
    pref_matrix = np.full((n_traders, 15), -1, dtype=np.int16)
    for i in range(n_traders):
        pref_matrix[i, : pref_len[i]] = rng.choice(np.arange(n_symbols), size=pref_len[i], replace=False)

    # Directional bias: most neutral, some buyers/sellers.
    directional_bias = rng.normal(0.0, 0.045, size=n_traders)
    directional_bias = np.clip(directional_bias, -0.16, 0.16)

    # Activity multipliers with ~10x spread.
    activity = rng.lognormal(mean=0.0, sigma=0.9, size=n_traders)
    activity = activity / np.min(activity)
    activity = np.clip(activity, 1.0, 10.0)
    activity /= activity.sum()

    desk_index = np.array([DESKS.index(d) for d in desk_arr], dtype=np.int8)

    return {
        "trader_ids": trader_ids_arr,
        "desk": desk_arr,
        "pref_strategy": pref_strategy_arr,
        "pref_matrix": pref_matrix,
        "pref_len": pref_len.astype(np.int8),
        "directional_bias": directional_bias.astype(np.float64),
        "activity_probs": activity.astype(np.float64),
        "desk_index": desk_index,
    }


def generate_day_mid_prices(
    rng: np.random.Generator, universe: Universe, n_days: int
) -> np.ndarray:
    dt = 1.0 / 252.0
    n_sym = universe.symbols.size
    z = rng.standard_normal(size=(n_sym, n_days))
    incr = (universe.mu[:, None] - 0.5 * universe.sigma[:, None] ** 2) * dt + universe.sigma[:, None] * np.sqrt(dt) * z
    log_path = np.log(universe.base_price)[:, None] + np.cumsum(incr, axis=1)
    return np.exp(log_path)


def sample_intraday_fraction(rng: np.random.Generator, n: int) -> np.ndarray:
    # U-shape mixture: open-heavy and close-heavy betas, plus small uniform-like center mass.
    mix = rng.random(n)
    x = np.empty(n, dtype=np.float64)
    m1 = mix < 0.45
    m2 = (mix >= 0.45) & (mix < 0.90)
    m3 = ~ (m1 | m2)
    x[m1] = rng.beta(0.55, 2.20, size=np.sum(m1))
    x[m2] = rng.beta(2.20, 0.55, size=np.sum(m2))
    x[m3] = rng.beta(2.00, 2.00, size=np.sum(m3))
    return x


def truncated_pareto(rng: np.random.Generator, n: int, low: float, high: float, alpha: float) -> np.ndarray:
    u = rng.random(n)
    a = (low / high) ** alpha
    vals = low / np.power(1.0 - u * (1.0 - a), 1.0 / alpha)
    return np.minimum(vals, high)


def generate_uuids(rng: np.random.Generator, n: int) -> np.ndarray:
    p1 = np.char.mod("%08x", rng.integers(0, 16**8, size=n, dtype=np.uint32))
    p2 = np.char.mod("%04x", rng.integers(0, 16**4, size=n, dtype=np.uint16))
    p3 = np.char.add("4", np.char.mod("%03x", rng.integers(0, 16**3, size=n, dtype=np.uint16)))
    var = rng.integers(8, 12, size=n, dtype=np.uint8)
    p4 = np.char.add(np.char.mod("%01x", var), np.char.mod("%03x", rng.integers(0, 16**3, size=n, dtype=np.uint16)))
    p5 = np.char.mod("%012x", rng.integers(0, 16**12, size=n, dtype=np.uint64))

    out = np.char.add(p1, "-")
    out = np.char.add(out, p2)
    out = np.char.add(out, "-")
    out = np.char.add(out, p3)
    out = np.char.add(out, "-")
    out = np.char.add(out, p4)
    out = np.char.add(out, "-")
    out = np.char.add(out, p5)
    return out.astype(object)


def main() -> None:
    args = parse_args()
    rng = np.random.default_rng(args.seed)

    if args.start_date and args.end_date:
        start = pd.Timestamp(args.start_date)
        end = pd.Timestamp(args.end_date)
    else:
        start, end = default_date_range()

    if end < start:
        raise ValueError("end-date must be >= start-date")

    trading_days = get_trading_days(start, end)
    if trading_days.empty:
        raise ValueError("No trading days in selected range.")

    n = int(args.rows)
    universe = build_universe(rng)
    traders = build_traders(rng, args.seed, universe.symbols.size)
    n_traders = traders["trader_ids"].size

    # Day sampling (weekday-only, holiday-filtered).
    day_weights = np.ones(trading_days.size, dtype=np.float64)
    day_weights /= day_weights.sum()
    day_idx = rng.choice(np.arange(trading_days.size), size=n, p=day_weights)

    # Trader sampling with activity multipliers.
    trader_idx = rng.choice(np.arange(n_traders), size=n, p=traders["activity_probs"])
    trader_ids = traders["trader_ids"][trader_idx]
    desk = traders["desk"][trader_idx]
    desk_idx = traders["desk_index"][trader_idx]

    # Symbol sampling: global Zipf + trader preference override.
    symbol_idx = rng.choice(np.arange(universe.symbols.size), size=n, p=universe.zipf_probs)
    use_pref = rng.random(n) < 0.55
    pref_rows = np.where(use_pref)[0]
    if pref_rows.size > 0:
        tr_pref = trader_idx[pref_rows]
        pref_lengths = traders["pref_len"][tr_pref].astype(np.int32)
        pref_pick = np.floor(rng.random(pref_rows.size) * pref_lengths).astype(np.int32)
        symbol_idx[pref_rows] = traders["pref_matrix"][tr_pref, pref_pick]

    # 3% spike days: 1-2 symbols each day with 3-5x symbol count boost.
    n_spike_days = max(1, int(0.03 * trading_days.size))
    spike_days = rng.choice(np.arange(trading_days.size), size=n_spike_days, replace=False)
    for d in spike_days:
        day_rows = np.where(day_idx == d)[0]
        if day_rows.size == 0:
            continue
        k = int(rng.integers(1, 3))
        sp_syms = rng.choice(np.arange(universe.symbols.size), size=k, replace=False, p=universe.zipf_probs)
        factors = rng.uniform(3.0, 5.0, size=k)
        for s_i, factor in zip(sp_syms, factors):
            current = np.sum(symbol_idx[day_rows] == s_i)
            target = min(day_rows.size, int(max(current + 1, current * factor)))
            need = max(0, target - current)
            if need > 0:
                pool = day_rows[symbol_idx[day_rows] != s_i]
                if pool.size > 0:
                    pick = rng.choice(pool, size=min(need, pool.size), replace=False)
                    symbol_idx[pick] = s_i

    tiers = universe.tiers[symbol_idx]

    # Side with trader directional bias.
    buy_prob = np.clip(0.5 + traders["directional_bias"][trader_idx], 0.05, 0.95)
    side_is_buy = rng.random(n) < buy_prob
    side = np.where(side_is_buy, "BUY", "SELL")

    # Time of day (U-shape) and timestamp construction with microsecond precision.
    x = sample_intraday_fraction(rng, n)
    micros_since_open = np.floor(x * (6.5 * 3600 * 1_000_000)).astype(np.int64)
    micros_since_open += rng.integers(0, 1_000_000, size=n, dtype=np.int64)
    micros_since_open = np.minimum(micros_since_open, int(6.5 * 3600 * 1_000_000) - 1)

    day_ns = trading_days.values.astype("datetime64[ns]").astype(np.int64)
    open_ns = (9 * 3600 + 30 * 60) * 1_000_000_000
    ts_ns = day_ns[day_idx] + open_ns + micros_since_open * 1_000
    timestamp = pd.to_datetime(ts_ns)

    # GBM mid-price: daily path per symbol + intraday GBM shock.
    day_mid = generate_day_mid_prices(rng, universe, trading_days.size)
    mid_base = day_mid[symbol_idx, day_idx]
    frac_day = x  # [0, 1]
    dt_intra = np.maximum(frac_day, 1e-6) / 252.0
    z_intra = rng.standard_normal(n)
    mu_row = universe.mu[symbol_idx]
    sigma_row = universe.sigma[symbol_idx]
    mid = mid_base * np.exp((mu_row - 0.5 * sigma_row**2) * dt_intra + sigma_row * np.sqrt(dt_intra) * z_intra)
    mid = np.maximum(mid, 0.50)

    spread = rng.uniform(universe.spread_lo[symbol_idx], universe.spread_hi[symbol_idx])
    price = np.where(side_is_buy, mid + 0.5 * spread, mid - 0.5 * spread)
    price = np.maximum(price, 0.50)

    # Quantity: Pareto-mix with block/institutional tails.
    u = rng.random(n)
    qty = np.empty(n, dtype=np.int64)

    retail = u < 0.945
    block = (u >= 0.945) & (u < 0.995)
    inst = u >= 0.995

    qty[retail] = np.round(truncated_pareto(rng, np.sum(retail), 100, 500, alpha=2.4)).astype(np.int64)
    qty[block] = np.round(truncated_pareto(rng, np.sum(block), 5_000, 50_000, alpha=1.8)).astype(np.int64)
    qty[inst] = np.round(truncated_pareto(rng, np.sum(inst), 100_000, 500_000, alpha=1.6)).astype(np.int64)

    # Tier 3 strictly smaller clips.
    t3 = tiers == 3
    if np.any(t3):
        shrink = rng.uniform(0.20, 0.60, size=np.sum(t3))
        qty[t3] = np.maximum(50, np.floor(qty[t3] * shrink).astype(np.int64))
        qty[t3] = np.minimum(qty[t3], 75_000)

    is_block = qty >= 5_000
    is_inst = qty >= 100_000

    # Venue by tier.
    tier_venue_probs = np.array(
        [
            [0.30, 0.33, 0.08, 0.03, 0.07, 0.03, 0.03, 0.13],  # Tier 1 (lit-heavy)
            [0.22, 0.25, 0.11, 0.05, 0.12, 0.07, 0.05, 0.13],  # Tier 2
            [0.14, 0.15, 0.08, 0.04, 0.22, 0.15, 0.04, 0.18],  # Tier 3 (dark 37%)
        ],
        dtype=np.float64,
    )
    venue_rand = rng.random(n)
    venue = np.empty(n, dtype=object)
    for t in (1, 2, 3):
        m = tiers == t
        if not np.any(m):
            continue
        cp = np.cumsum(tier_venue_probs[t - 1])
        picks = np.searchsorted(cp, venue_rand[m], side="right")
        venue[m] = np.array(VENUES, dtype=object)[picks]

    # Order type by desk with HFT LIMIT/PEGGED dominance.
    desk_order_probs = {
        "EQ_FLOW": np.array([0.25, 0.55, 0.08, 0.04, 0.08]),
        "EQ_ARBS": np.array([0.18, 0.62, 0.07, 0.04, 0.09]),
        "STAT_ARB": np.array([0.12, 0.68, 0.07, 0.04, 0.09]),
        "MOMENTUM": np.array([0.42, 0.42, 0.09, 0.02, 0.05]),
        "MARKET_MAKING": np.array([0.05, 0.71, 0.02, 0.03, 0.19]),
        "INDEX_ARB": np.array([0.20, 0.57, 0.06, 0.07, 0.10]),
        "RISK_ARB": np.array([0.20, 0.58, 0.09, 0.04, 0.09]),
        "QUANT_MACRO": np.array([0.22, 0.55, 0.10, 0.04, 0.09]),
        "HFT_DESK": np.array([0.01, 0.76, 0.00, 0.00, 0.23]),
        "PRIME_SERVICES": np.array([0.15, 0.63, 0.06, 0.06, 0.10]),
        "PROGRAM_TRADING": np.array([0.10, 0.64, 0.06, 0.10, 0.10]),
        "DERIVATIVES_HEDGE": np.array([0.18, 0.58, 0.10, 0.05, 0.09]),
    }
    order_type = np.empty(n, dtype=object)
    o_rand = rng.random(n)
    for d in DESKS:
        m = desk == d
        if not np.any(m):
            continue
        cp = np.cumsum(desk_order_probs[d])
        picks = np.searchsorted(cp, o_rand[m], side="right")
        order_type[m] = np.array(ORDER_TYPES, dtype=object)[picks]

    # ICEBERG only on block/institutional prints.
    not_block = ~(is_block | is_inst)
    bad_iceberg = (order_type == "ICEBERG") & not_block
    order_type[bad_iceberg] = "LIMIT"
    # Promote some block/institutional to ICEBERG where desk isn't HFT.
    promote = (is_block | is_inst) & (desk != "HFT_DESK") & (rng.random(n) < 0.22)
    order_type[promote] = "ICEBERG"

    # Strategy assignment: preferred 70%, desk-random 30%.
    strategy = np.empty(n, dtype=object)
    pref_strategy = traders["pref_strategy"][trader_idx]
    use_pref_strategy = rng.random(n) < 0.70
    strategy[use_pref_strategy] = pref_strategy[use_pref_strategy]
    for d in DESKS:
        m = (~use_pref_strategy) & (desk == d)
        if np.any(m):
            choices = np.array(DESK_STRATEGIES[d], dtype=object)
            strategy[m] = choices[rng.integers(0, len(choices), size=np.sum(m))]

    # Latency from order type + venue with IEX and dark pool effects.
    latency = np.empty(n, dtype=np.int64)
    m_market = order_type == "MARKET"
    m_limit = order_type == "LIMIT"
    m_stop = order_type == "STOP_LIMIT"
    m_ice = order_type == "ICEBERG"
    m_peg = order_type == "PEGGED"

    latency[m_market] = rng.integers(50, 501, size=np.sum(m_market))
    latency[m_limit] = rng.integers(100, 2001, size=np.sum(m_limit))
    latency[m_stop] = rng.integers(300, 3001, size=np.sum(m_stop))
    latency[m_ice] = rng.integers(400, 4201, size=np.sum(m_ice))
    latency[m_peg] = rng.integers(80, 1501, size=np.sum(m_peg))

    iex = venue == "IEX"
    latency[iex] += 350
    dark = (venue == "DARK_POOL_A") | (venue == "DARK_POOL_B")
    latency[dark] = rng.integers(500, 5001, size=np.sum(dark))

    hft = desk == "HFT_DESK"
    latency[hft] = np.maximum(30, (latency[hft] * 0.55).astype(np.int64))

    # Currency & notional.
    ccy_labels = np.array(list(FX_USD.keys()), dtype=object)
    currency = ccy_labels[universe.currency_idx[symbol_idx]]
    fx = np.vectorize(FX_USD.get)(currency).astype(np.float64)
    notional = qty.astype(np.float64) * price

    # Cancellation model (~4% overall, LIMIT>MARKET, HFT~15%).
    p_cancel = np.full(n, 0.010, dtype=np.float64)
    p_cancel += 0.040 * (order_type == "LIMIT")
    p_cancel += 0.030 * (order_type == "PEGGED")
    p_cancel += 0.012 * (order_type == "STOP_LIMIT")
    p_cancel += 0.020 * (order_type == "ICEBERG")
    p_cancel -= 0.008 * (order_type == "MARKET")
    p_cancel += 0.090 * hft
    p_cancel = np.clip(p_cancel, 0.001, 0.70)
    scale = 0.04 / np.mean(p_cancel)
    p_cancel = np.clip(p_cancel * scale, 0.001, 0.70)
    is_cancelled = rng.random(n) < p_cancel

    # PnL model in USD with desk-specific edge/variance and size correlation.
    notional_usd = notional * fx
    edge_bps = np.empty(n, dtype=np.float64)

    mm_or_hft = (desk == "MARKET_MAKING") | (desk == "HFT_DESK")
    momentum = desk == "MOMENTUM"
    other = ~(mm_or_hft | momentum)

    edge_bps[mm_or_hft] = rng.normal(1.5, 2.2, size=np.sum(mm_or_hft))
    edge_bps[other] = rng.normal(0.0, 4.5, size=np.sum(other))

    m_n = np.sum(momentum)
    if m_n > 0:
        base = rng.normal(0.0, 10.0, size=m_n)
        jumps = (rng.random(m_n) < 0.025) * rng.normal(0.0, 80.0, size=m_n)
        edge_bps[momentum] = base + jumps

    pnl = notional_usd * (edge_bps / 10_000.0)

    # Cancelled rows: pnl/notional are null.
    pnl = pnl.astype(np.float64)
    notional = notional.astype(np.float64)
    pnl[is_cancelled] = np.nan
    notional[is_cancelled] = np.nan

    # IDs
    trade_id = generate_uuids(rng, n)
    fake = Faker()
    Faker.seed(args.seed + 1)
    cpty_pool = np.array([f"CP_{fake.unique.bothify(text='??####').upper()}" for _ in range(240)], dtype=object)
    counterparty_id = cpty_pool[rng.integers(0, cpty_pool.size, size=n)]

    df = pd.DataFrame(
        {
            "trade_id": trade_id,
            "timestamp": timestamp,
            "symbol": universe.symbols[symbol_idx],
            "trader_id": trader_ids,
            "desk": desk,
            "strategy": strategy,
            "side": side,
            "quantity": qty,
            "price": price.astype(np.float64),
            "notional": notional,
            "currency": currency,
            "pnl": pnl,
            "venue": venue,
            "order_type": order_type,
            "latency_us": latency,
            "is_cancelled": is_cancelled,
            "counterparty_id": counterparty_id,
        }
    )

    # Output
    output = args.output.lower()
    if output.endswith(".parquet"):
        df.to_parquet(args.output, index=False)
    elif output.endswith(".csv"):
        df.to_csv(args.output, index=False)
    else:
        raise ValueError("Output extension must be .parquet or .csv")

    # Summary table
    non_cancel = df.loc[~df["is_cancelled"]]
    summary = pd.DataFrame(
        {
            "metric": [
                "row_count",
                "date_start",
                "date_end",
                "unique_symbols",
                "unique_traders",
                "unique_desks",
                "pct_cancelled",
                "mean_notional",
                "median_notional",
                "p99_notional",
            ],
            "value": [
                int(len(df)),
                df["timestamp"].min(),
                df["timestamp"].max(),
                int(df["symbol"].nunique()),
                int(df["trader_id"].nunique()),
                int(df["desk"].nunique()),
                float(df["is_cancelled"].mean() * 100.0),
                float(non_cancel["notional"].mean()),
                float(non_cancel["notional"].median()),
                float(non_cancel["notional"].quantile(0.99)),
            ],
        }
    )

    pnl_by_desk = (
        non_cancel.groupby("desk", observed=True)["pnl"]
        .agg(mean_pnl="mean", median_pnl="median")
        .reset_index()
        .sort_values("desk")
    )

    print("\n=== SUMMARY ===")
    print(summary.to_string(index=False))
    print("\n=== PNL BY DESK (USD) ===")
    print(pnl_by_desk.to_string(index=False))

    # Design Notes
    # 1) GBM process:
    #    A per-symbol daily GBM path is generated across all trading days:
    #      S_t = S_{t-1} * exp((mu - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)
    #    with dt=1/252 and tier-specific mu/sigma. Each trade then applies a small intraday GBM shock
    #    based on its intraday fraction to produce execution mid-prices that remain strictly positive.
    #
    # 2) U-shaped intraday volume:
    #    Intraday trade-time fractions are sampled from a mixture of Beta distributions:
    #    one open-heavy, one close-heavy, and a small center component. This produces high open/close
    #    activity with a midday dip, then timestamps are mapped to 09:30-16:00 market hours.
    #
    # 3) Simplifications:
    #    The model omits full limit-order-book dynamics (queue position, hidden liquidity interaction,
    #    and adaptive spread formation). Instead, it uses tier-aware spread, venue/latency coupling,
    #    desk-conditioned behavior, and GBM-driven prices. These are sufficient for benchmarking pipelines,
    #    storage engines, and analytics workloads while preserving realistic first-order market structure.


if __name__ == "__main__":
    main()
