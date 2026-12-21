# payslip-price-study

Three checks behind the article "A price that still matches next week", about pricing real USDC income on Solana with the CoinGecko API for [Payslip](https://payslip-solana.vercel.app).

Checks 1 and 2 run on the keyless public APIs. Check 3 calls a wallet endpoint that needs an Analyst plan key. The CoinGecko response itself is not kept in this repo; `data/` holds the chain side and the per-row result of the comparison, so you can print it again without a key.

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

**3. CoinGecko's wallet transfers endpoint against the chain.**
The Payslip demo wallet `8YxtT7Af1LHedf1R5VB4TTksu8kKL1R9TWuc7TbqE2Yc`, 1 to 8 December 2026. One call to `/onchain/networks/solana/wallets/{address}/transfers?from=2026-12-01&to=2026-12-09`, compared with a list built from public Solana RPC.

- the chain side took 13 RPC calls: 2 `getTokenAccountsByOwner`, 3 `getSignaturesForAddress` (the wallet and its 2 token accounts), 8 `getTransaction`. Signatures of the wallet alone missed 4 of the 8 transfers, because a transfer into a token account that already exists doesn't list the owner.
- CoinGecko returned 8 transfers in one page. All 8 match the chain on transaction, token, amount, direction and block time to the second. No extra rows.
- the endpoint docs say native SOL transfers "are not supported yet". On 18 December the response included both native SOL transfers, with `token_address` `11111111111111111111111111111111`.
- the response has no spam or risk field: the two transfers of BRUH (`PgFtGG...pump`, a pump.fun token) come back exactly like USDC, so deciding which tokens count is up to you.

Limit: one wallet, 8 incoming transfers, no outgoing ones.

## Repeat it

```bash
python3 scripts/analyze.py              # recompute checks 1 and 2 from data/, no network
python3 scripts/granularity_drift.py    # new drift run, about 2 minutes
python3 scripts/pools.py longtail       # new long-tail pool run, about 30 minutes
python3 scripts/pools.py active         # new active-token pool run
python3 scripts/charts.py               # redraw charts/ (needs matplotlib)
python3 scripts/wallet_check.py compare # print check 3 from data/, no network
python3 scripts/wallet_check.py rpc     # new chain side, public RPC
CG_PRO_KEY=... python3 scripts/wallet_check.py coingecko   # new CoinGecko call, compared in memory, Analyst plan key
```

New runs give different numbers: prices move and pools die. The files in `data/` are the snapshot the article uses.

## Files

- `data/granularity_drift.json` - per-coin results of measurement 1
- `data/longtail_sample.json` - the 200 sampled tokens (CoinGecko id, mint)
- `data/longtail_pools_raw.json`, `data/active_pools_raw.json` - every pool returned, with reserve, last trade time, price and 24h volume
- `data/wallet_rpc.json` - chain side of check 3, every balance change with signature, token, amount, direction and block time
- `data/wallet_check3_result.json` - result of check 3: for each chain row, whether CoinGecko returned it and whether amount, direction and block time agree. The CoinGecko response itself is not stored
- `charts/` - images used in the article

MIT licence.
