# Recompute every number in the article from the raw files in ../data. No network.
import calendar, json, os, statistics as st, time
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
DAY = 86400

def pools(name):
    d = json.load(open(os.path.join(DATA, f"{name}_pools_raw.json")))
    now = calendar.timegm(time.strptime(d["finished"], "%Y-%m-%dT%H:%M:%SZ"))
    multi = top_silent_1d = top_dead_30d = other_alive = 0; ratios = []
    for t in d["tokens"]:
        ps = [p for p in t["pools"] if p["price"] and p["last"]]
        if len(ps) < 2: continue
        multi += 1
        top = max(ps, key=lambda p: p["reserve"])
        live = max(ps, key=lambda p: int(p["last"]))
        age = now - int(top["last"])
        if age > DAY: top_silent_1d += 1
        if age > 30 * DAY:
            top_dead_30d += 1
            if now - int(live["last"]) < 30 * DAY:
                other_alive += 1; ratios.append(top["price"] / live["price"])
    print(f"{name}: {len(d['tokens'])} tokens with pools, {multi} with 2+ pools, snapshot {d['finished']}")
    print(f"  biggest-reserve pool silent > 1 day: {top_silent_1d} ({top_silent_1d / multi:.0%})")
    print(f"  biggest-reserve pool silent > 30 days: {top_dead_30d} ({top_dead_30d / multi:.0%}), another pool traded in the last 30 days: {other_alive}")
    if ratios:
        ratios.sort()
        print(f"  dead-pool price / live-pool price: median {st.median(ratios):.1f}x, higher in {sum(r > 1 for r in ratios)} of {len(ratios)}")

def drift():
    d = json.load(open(os.path.join(DATA, "granularity_drift.json")))
    print(f"granularity drift, taken {d['taken']} (a payment 2.5 min after each 5-minute point of the last day):")
    total = 0
    for coin, c in d["coins"].items():
        total += c["payments"]
        moved = f"{c['moved'] / c['payments']:.1%}" if c["moved"] else "n/a (price below 6-decimal rounding)"
        print(f"  {coin:26} payments {c['payments']}  price changed in {moved}  median {c['median_pct']:.3f}%  p90 {c['p90_pct']:.3f}%  max {c['max_pct']:.3f}%")
    print(f"  total payments {total}")

drift(); pools("longtail"); pools("active")
