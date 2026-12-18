# For each Solana token, list its pools with include_inactive_source=true and keep reserve,
# last trade time, token price and 24h volume of every pool.
#   python3 pools.py longtail   -> 200 random Solana tokens from CoinGecko's coin list (seed 1812)
#   python3 pools.py active     -> tokens of the top 200 pools on GeckoTerminal right now
# Keyless public GeckoTerminal API, about 30 calls a minute, so a run takes 15-40 minutes.
import json, os, random, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "..", "data")
GT = "https://api.geckoterminal.com/api/v2"
SKIP = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}  # SOL, USDC, USDT

def get(url):
    for _ in range(6):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "price-study/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(2.2)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(30 if e.code == 429 else 5)
        except Exception:
            time.sleep(5)
    return None

def longtail_tokens():
    path = os.path.join(DATA, "longtail_sample.json")
    if not os.path.exists(path):
        coins = get("https://api.coingecko.com/api/v3/coins/list?include_platform=true")
        sol = [(c["id"], c["platforms"]["solana"]) for c in coins if c.get("platforms", {}).get("solana")]
        random.seed(1812)
        json.dump(random.sample(sol, 200), open(path, "w"))
    return [mint for _, mint in json.load(open(path))]

def active_tokens():
    out = []
    for page in range(1, 11):
        d = get(f"{GT}/networks/solana/pools?page={page}")
        for p in (d or {}).get("data", []):
            for side in ("base_token", "quote_token"):
                mint = p["relationships"][side]["data"]["id"].split("_", 1)[1]
                if mint not in SKIP and mint not in out: out.append(mint)
    return out

mode = sys.argv[1] if len(sys.argv) > 1 else "longtail"
started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
tokens = longtail_tokens() if mode == "longtail" else active_tokens()
rows = []
for mint in tokens:
    d = get(f"{GT}/networks/solana/tokens/{mint}/pools?page=1&include_inactive_source=true")
    if not d or not d.get("data"): continue
    pools = []
    for p in d["data"]:
        a = p["attributes"]
        is_base = p["relationships"]["base_token"]["data"]["id"].endswith(mint)
        price = a.get("base_token_price_usd") if is_base else a.get("quote_token_price_usd")
        pools.append({"addr": a["address"], "reserve": float(a.get("reserve_in_usd") or 0), "last": a.get("last_trade_timestamp"),
                      "price": float(price) if price else None, "vol24": float((a.get("volume_usd") or {}).get("h24") or 0)})
    rows.append({"token": mint, "pools": pools})
out = {"started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tokens": rows}
json.dump(out, open(os.path.join(DATA, f"{mode}_pools_raw.json"), "w"))
print(mode, "tokens", len(tokens), "with pools", len(rows))
