# Trap 1 at scale: a payment priced from today's 5-minute points, rechecked later against hourly points.
import json, time, urllib.request, os, statistics as st
OUT = os.path.dirname(os.path.abspath(__file__))
def get(q):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.coingecko.com/api/v3"+q, headers={"User-Agent":"price-study/1.0"}), timeout=30) as r:
                time.sleep(3); return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(40 if e.code==429 else 5)
    return None
now = int(time.time()); a, b = now - 82800, now - 3600
res = {"taken": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "coins": {}}
for coin in ["solana","usd-coin","jupiter-exchange-solana","bonk","dogwifcoin","pyth-network","raydium","jito-governance-token"]:
    five = get(f"/coins/{coin}/market_chart/range?vs_currency=usd&from={a}&to={b}")
    hour = get(f"/coins/{coin}/market_chart/range?vs_currency=usd&from={a-86400*2}&to={b+3600}")
    if not five or not hour: continue
    F = five["prices"]; H = [p for p in hour["prices"]]
    diffs = []; moved = 0
    for i in range(len(F)):
        t = F[i][0] + 150000  # payment 2.5 minutes after a 5-minute point
        if t > b*1000: break
        pf = min(F, key=lambda p: abs(p[0]-t)); ph = min(H, key=lambda p: abs(p[0]-t))
        d = abs(ph[1]-pf[1]) / pf[1] * 100; diffs.append(d)
        if round(ph[1], 6) != round(pf[1], 6): moved += 1
    diffs.sort()
    res["coins"][coin] = {"five_min_points": len(F), "hourly_points": len(H), "payments": len(diffs), "moved": moved,
        "median_pct": st.median(diffs), "p90_pct": diffs[int(len(diffs)*0.9)], "max_pct": diffs[-1]}
    print(coin, res["coins"][coin], flush=True)
json.dump(res, open(os.path.join(OUT, "..", "data", "granularity_drift.json"), "w"), indent=1)
