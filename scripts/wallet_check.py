"""Check CoinGecko's wallet transfers endpoint against the Solana chain.

Two independent lists of the demo wallet's token transfers for 1-8 December 2026:
  1. Solana RPC: every signature of the wallet, then the token balance change of
     each transaction for accounts the wallet owns.
  2. CoinGecko: GET /onchain/networks/solana/wallets/{address}/transfers
     (Analyst plan and above). The key is read from the CG_PRO_KEY environment
     variable and is never written to disk or printed.

The CoinGecko response is not stored in this repo. The coingecko mode compares
it with the chain list in memory and saves only the result of that comparison:
for each chain row, whether CoinGecko had it and whether amount, direction and
block time agree, plus the number of CoinGecko rows with no chain row.

Usage:
  python3 scripts/wallet_check.py rpc        # chain side, no key needed
  CG_PRO_KEY=... python3 scripts/wallet_check.py coingecko   # call CoinGecko, save the comparison
  python3 scripts/wallet_check.py compare    # offline, print the saved comparison
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal

WALLET = "8YxtT7Af1LHedf1R5VB4TTksu8kKL1R9TWuc7TbqE2Yc"
FROM = "2026-12-01"
TO = "2026-12-09"  # exclusive end of 8 December
RPC = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
RPC_FILE = os.path.join(DATA, "wallet_rpc.json")
CHECK_FILE = os.path.join(DATA, "wallet_check3_result.json")


def ts(day):
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def post(body):
    req = urllib.request.Request(RPC, json.dumps(body).encode(), {"Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
            if "error" in out:
                raise RuntimeError(out["error"])
            return out["result"]
        except Exception as e:  # public RPC rate limits
            if attempt == 5:
                raise
            time.sleep(2 * (attempt + 1))


TOKEN_PROGRAMS = ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"]


def signatures(address, lo, hi):
    out, before = [], None
    while True:
        opts = {"limit": 1000}
        if before:
            opts["before"] = before
        page = post({"jsonrpc": "2.0", "id": 1, "method": "getSignaturesForAddress", "params": [address, opts]})
        if not page:
            break
        out += page
        before = page[-1]["signature"]
        if page[-1].get("blockTime", hi) < lo or len(page) < 1000:
            break
    return [s for s in out if s.get("blockTime") and lo <= s["blockTime"] < hi and s.get("err") is None]


def rpc_side():
    lo, hi = ts(FROM), ts(TO)
    # A transfer into a token account that already exists does not list the wallet itself,
    # so the wallet's token accounts are walked too.
    accounts = []
    for prog in TOKEN_PROGRAMS:
        res = post({"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner",
                    "params": [WALLET, {"programId": prog}, {"encoding": "jsonParsed"}]})
        accounts += [a["pubkey"] for a in res["value"]]
    seen = {}
    for addr in [WALLET] + accounts:
        for s in signatures(addr, lo, hi):
            seen[s["signature"]] = s
        time.sleep(0.3)
    sigs = sorted(seen.values(), key=lambda s: s["blockTime"])
    rows = []
    for s in sigs:
        tx = post({"jsonrpc": "2.0", "id": 1, "method": "getTransaction",
                   "params": [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]})
        meta = tx["meta"]
        change = {}
        for side, sign in (("preTokenBalances", -1), ("postTokenBalances", 1)):
            for b in meta.get(side) or []:
                if b.get("owner") != WALLET:
                    continue
                amt = Decimal(b["uiTokenAmount"]["amount"]) / (Decimal(10) ** b["uiTokenAmount"]["decimals"])
                change[b["mint"]] = change.get(b["mint"], Decimal(0)) + sign * amt
        for mint, d in change.items():
            if d != 0:
                rows.append({"signature": s["signature"], "block_time": s["blockTime"], "mint": mint,
                             "direction": "in" if d > 0 else "out", "amount": str(abs(d))})
        keys = [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
        if WALLET in keys:
            i = keys.index(WALLET)
            sol = Decimal(meta["postBalances"][i] - meta["preBalances"][i]) / Decimal(10**9)
            fee_payer = i == 0
            if fee_payer:
                sol += Decimal(meta["fee"]) / Decimal(10**9)
            if sol != 0:
                rows.append({"signature": s["signature"], "block_time": s["blockTime"], "mint": "SOL (native)",
                             "direction": "in" if sol > 0 else "out", "amount": str(abs(sol))})
        time.sleep(0.3)
    out = {"wallet": WALLET, "from": FROM, "to_exclusive": TO, "rpc": urllib.parse.urlsplit(RPC).netloc,  # host only: a key can sit in the path or query
           "fetched_at": datetime.now(timezone.utc).isoformat(), "token_accounts": len(accounts), "signatures": len(sigs), "rows": rows}
    json.dump(out, open(RPC_FILE, "w"), indent=1)
    print(f"RPC: {len(sigs)} signatures, {len(rows)} balance changes -> {RPC_FILE}")


NATIVE = "11111111111111111111111111111111"  # how the CoinGecko response marks native SOL


def fetch_cg(key):
    rows, cursor, pages = [], None, 0
    while True:
        q = f"from={FROM}&to={TO}" + (f"&cursor={cursor}" if cursor else "")
        url = f"https://pro-api.coingecko.com/api/v3/onchain/networks/solana/wallets/{WALLET}/transfers?{q}"
        req = urllib.request.Request(url, headers={"x-cg-pro-api-key": key, "accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        pages += 1
        rows += [item.get("attributes", item) for item in body.get("data") or []]
        cursor = (body.get("meta") or {}).get("next_cursor")
        if not cursor:
            return rows, pages


def check(rpc, cg):
    out, used = [], set()
    for r in rpc:
        mint = NATIVE if r["mint"] == "SOL (native)" else r["mint"]
        hit = [i for i, c in enumerate(cg) if c["tx_hash"] == r["signature"] and c["token_address"] == mint]
        row = {"signature": r["signature"], "mint": r["mint"], "found": bool(hit)}
        if hit:
            c = cg[hit[0]]
            used.add(hit[0])
            amt = c.get("amount")
            if amt is None:
                amt = str(Decimal(c["amount_raw"]) / (Decimal(10) ** int(c["decimals"])))
            cg_ts = int(datetime.strptime(c["block_timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
            row.update({"amount_equal": Decimal(str(amt)) == Decimal(r["amount"]),
                        "direction_equal": c["direction"] == r["direction"],
                        "time_equal": cg_ts == r["block_time"],
                        "native_sol_marked_as": NATIVE if mint == NATIVE else None})
        out.append(row)
    return out, len(cg) - len(used)


def coingecko_side():
    key = os.environ.get("CG_PRO_KEY")
    if not key:
        sys.exit("CG_PRO_KEY is not set")
    cg, pages = fetch_cg(key)
    rows, extra = check(json.load(open(RPC_FILE))["rows"], cg)
    out = {"wallet": WALLET, "from": FROM, "to": TO, "fetched_at": datetime.now(timezone.utc).isoformat(),
           "endpoint": "/onchain/networks/solana/wallets/{address}/transfers", "pages": pages,
           "coingecko_rows": len(cg), "coingecko_rows_without_chain_row": extra, "rows": rows}
    json.dump(out, open(CHECK_FILE, "w"), indent=1)
    print(f"CoinGecko: {len(cg)} transfers in {pages} page(s), comparison -> {CHECK_FILE}")
    compare()


def compare():
    rpc = {(r["signature"], r["mint"]): r for r in json.load(open(RPC_FILE))["rows"]}
    res = json.load(open(CHECK_FILE))
    print(f"RPC rows: {len(rpc)}, CoinGecko rows: {res['coingecko_rows']} (fetched {res['fetched_at'][:10]})")
    matched = 0
    for row in res["rows"]:
        r = rpc[(row["signature"], row["mint"])]
        status = "missing"
        if row["found"]:
            bad = [k for k in ("amount", "direction", "time") if not row[k + "_equal"]]
            status = "match (amount, direction, time)" if not bad else "differs: " + ", ".join(bad)
            matched += not bad
        t = datetime.fromtimestamp(r["block_time"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        label = "SOL" if r["mint"] == "SOL (native)" else r["mint"][:8]
        print(f"{t}  {r['direction']:3}  {r['amount']:>14}  {label:8}  {r['signature'][:10]}  {status}")
    print(f"matched {matched} of {len(rpc)} chain rows; CoinGecko rows with no chain row: {res['coingecko_rows_without_chain_row']}")


if __name__ == "__main__":
    {"rpc": rpc_side, "coingecko": coingecko_side, "compare": compare}[sys.argv[1] if len(sys.argv) > 1 else "compare"]()
