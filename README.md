# payslip-price-study

Two measurements behind the article "A price that still matches next week", about pricing real USDC income on Solana with the CoinGecko API for [Payslip](https://payslip-solana.vercel.app).

Everything here runs on the keyless public APIs. No key, no account.

## What was measured (18 December 2026)

**1. A price you compute today can come out different when someone rechecks it later.**
`/coins/{id}/market_chart/range` without `interval` returns 5-minute points for a range inside the last day and hourly points for anything older. We took 8 Solana coins, put a payment 2.5 minutes after each 5-minute point of the last day (263 payments per coin, 2,104 in all), priced each one from the 5-minute points, then priced it again from the hourly points you get when the same range is asked for as part of a longer range.

| Coin | Median change | 1 payment in 10 moves more than | Worst |
|---|---|---|---|
| USDC | 0.001% | 0.004% | 0.009% |
| SOL | 0.13% | 0.48% | 1.31% |
| JUP | 0.15% | 0.58% | 1.31% |
| BONK | 0.16% | 0.59% | 1.34% |
| WIF | 0.15% | 0.69% | 2.25% |
| PYTH | 0.14% | 0.61% | 1.87% |
| RAY | 0.18% | 0.70% | 1.62% |
| JTO | 0.16% | 0.70% | 2.74% |

Limit: the later recheck is simulated by asking for a longer range, which returns hourly points. It is not a recheck made a day later on the same call.

**2. In the long tail, the pool with the biggest reserve is often a dead pool.**
200 random Solana tokens from `/coins/list?include_platform=true` (6,824 Solana tokens on the list, seed 1812). For each, `/networks/solana/tokens/{mint}/pools?include_inactive_source=true` on the GeckoTerminal host. 164 had pools, 151 had two or more.

- biggest-reserve pool silent for more than a day: 91 of 151 (60%)
- silent for more than 30 days: 50 of 151 (33%); in 49 of those another pool of the same token traded in the last 30 days
- price in the dead pool divided by price in the live pool: median 46x, higher in 47 of 49

For comparison, the tokens of the 200 most traded Solana pools: 134 with two or more pools, the biggest pool silent for more than a day in 1 case, never more than 30 days.

Without `include_inactive_source=true` the pool list has no `last_trade_timestamp`, so you can't tell which pool is dead.

## Repeat it

```bash
python3 scripts/analyze.py              # recompute every number above from data/, no network
python3 scripts/granularity_drift.py    # new drift run, about 2 minutes
python3 scripts/pools.py longtail       # new long-tail pool run, about 30 minutes
python3 scripts/pools.py active         # new active-token pool run
python3 scripts/charts.py               # redraw charts/ (needs matplotlib)
```

New runs give different numbers: prices move and pools die. The files in `data/` are the snapshot the article uses.

## Files

- `data/granularity_drift.json` - per-coin results of measurement 1
- `data/longtail_sample.json` - the 200 sampled tokens (CoinGecko id, mint)
- `data/longtail_pools_raw.json`, `data/active_pools_raw.json` - every pool returned, with reserve, last trade time, price and 24h volume
- `charts/` - images used in the article

MIT licence.
