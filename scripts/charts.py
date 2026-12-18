# Draw the article's charts from ../data. Needs matplotlib.
import calendar, json, os, time
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "..", "data"); OUT = os.path.join(HERE, "..", "charts")
INK, GREY, ACC, RED, GREEN = "#1f2933", "#9aa5b1", "#3e63dd", "#d64545", "#2f9e6e"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": GREY, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})

# 1. drift by coin
d = json.load(open(os.path.join(DATA, "granularity_drift.json")))["coins"]
names = {"usd-coin": "USDC", "solana": "SOL", "jupiter-exchange-solana": "JUP", "pyth-network": "PYTH", "dogwifcoin": "WIF",
         "bonk": "BONK", "jito-governance-token": "JTO", "raydium": "RAY"}
order = sorted(d, key=lambda c: d[c]["p90_pct"])
fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
y = range(len(order))
ax.barh([i + 0.2 for i in y], [d[c]["p90_pct"] for c in order], height=0.38, color=ACC, label="1 payment in 10 moves more than this")
ax.barh([i - 0.2 for i in y], [d[c]["median_pct"] for c in order], height=0.38, color=GREY, label="median move")
for i, c in enumerate(order):
    ax.text(d[c]["p90_pct"] + 0.01, i + 0.2, (f"{d[c]['p90_pct']:.3f}%" if d[c]["p90_pct"] < 0.01 else f"{d[c]['p90_pct']:.2f}%"), va="center", fontsize=10, color=INK)
ax.set_yticks(list(y)); ax.set_yticklabels([names[c] for c in order])
ax.set_xlabel("price change when a 5-minute price is rechecked against hourly points (%)")
ax.set_title("Priced from 5-minute points, rechecked against hourly: 2,104 payments, 8 coins", loc="left", fontsize=14, color=INK, pad=12)
ax.legend(frameon=False, loc="lower right", fontsize=10)
fig.text(0.01, 0.01, "CoinGecko /coins/{id}/market_chart/range, keyless, 18 Dec 2026. Data: github.com/DmitriyTopka/payslip-price-study", fontsize=8, color=GREY)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(os.path.join(OUT, "1-granularity-drift.png")); plt.close(fig)

# 2. biggest pool status, long tail vs active
def status(name):
    raw = json.load(open(os.path.join(DATA, f"{name}_pools_raw.json")))
    now = calendar.timegm(time.strptime(raw["finished"], "%Y-%m-%dT%H:%M:%SZ"))
    a = s = dd = 0
    for t in raw["tokens"]:
        ps = [p for p in t["pools"] if p["price"] and p["last"]]
        if len(ps) < 2: continue
        age = now - int(max(ps, key=lambda p: p["reserve"])["last"])
        if age <= 86400: a += 1
        elif age <= 30 * 86400: s += 1
        else: dd += 1
    n = a + s + dd
    return [a / n * 100, s / n * 100, dd / n * 100], n
lt, nlt = status("longtail"); ac, nac = status("active")
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
labels = [f"Random long-tail tokens\n({nlt} with 2+ pools)", f"Most traded tokens\n({nac} with 2+ pools)"]
for row, vals in enumerate([lt, ac]):
    left = 0
    for v, col, txt in zip(vals, [GREEN, "#f0b429", RED], ["traded in the last day", "silent 1 to 30 days", "silent over 30 days"]):
        ax.barh(row, v, left=left, color=col, height=0.55, label=txt if row == 0 else None)
        if v >= 6: ax.text(left + v / 2, row, f"{v:.0f}%", ha="center", va="center", color="white", fontsize=12, fontweight="bold")
        left += v
ax.set_yticks([0, 1]); ax.set_yticklabels(labels); ax.invert_yaxis(); ax.set_xlim(0, 100)
ax.set_xlabel("share of tokens, by when the pool with the biggest reserve last traded (%)")
ax.set_title("The biggest pool is often not the pool that trades", loc="left", fontsize=14, color=INK, pad=12)
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.28), fontsize=10)
fig.text(0.01, 0.01, "GeckoTerminal /networks/solana/tokens/{mint}/pools?include_inactive_source=true, 18 Dec 2026", fontsize=8, color=GREY)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(os.path.join(OUT, "2-longtail-pools.png")); plt.close(fig)

# 3. flow: who answers what
fig, ax = plt.subplots(figsize=(10, 4.4), dpi=150); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 4.4)
def box(x, y, w, h, title, sub, col):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.15", fc="white", ec=col, lw=2))
    ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=12.5, fontweight="bold", color=INK)
    ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=9.5, color=INK)
def arrow(x1, y1, x2, y2, txt=""):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.4))
    if txt: ax.text((x1 + x2) / 2 - 0.15, (y1 + y2) / 2 + (0.3 if y1 > y2 else -0.35), txt, ha="center", fontsize=9, color=INK)
box(0.2, 2.6, 2.6, 1.3, "Solana RPC", "how much arrived, from whom", ACC)
box(0.2, 0.5, 2.6, 1.3, "CoinGecko API", "what it was worth then", ACC)
box(3.9, 1.55, 2.4, 1.3, "Signed statement", "closed period, or a warning", INK)
box(7.3, 2.6, 2.5, 1.3, "Recheck next week", "same calls, same answer", GREEN)
box(7.3, 0.5, 2.5, 1.3, "Edited number", "row and total turn red", RED)
arrow(2.85, 3.2, 3.9, 2.45, "amount"); arrow(2.85, 1.15, 3.9, 1.95, "price")
arrow(6.35, 2.45, 7.3, 3.2); arrow(6.35, 1.95, 7.3, 1.15)
ax.text(0.2, 4.2, "Each number is checked against its own source", fontsize=14, color=INK, fontweight="bold")
fig.savefig(os.path.join(OUT, "3-flow.png"), bbox_inches="tight"); plt.close(fig)
print("ok")

# 4. cover, 1000x420
fig = plt.figure(figsize=(10, 4.2), dpi=100); fig.patch.set_facecolor("#0f1720")
fig.text(0.05, 0.80, "A price that still matches next week", fontsize=30, color="white", fontweight="bold")
fig.text(0.05, 0.68, "Pricing real USDC income on Solana with the CoinGecko API", fontsize=15, color="#c9d2dc")
for x, big, small in [(0.05, "2,104", "payments priced twice:\nabout 9 in 10 moved"),
                      (0.37, "33%", "long-tail tokens with 2+ pools:\nbiggest pool silent 30+ days"),
                      (0.69, "46x", "median gap between dead\nand live pool price")]:
    fig.text(x, 0.36, big, fontsize=40, color="#7aa2ff", fontweight="bold")
    fig.text(x, 0.12, small, fontsize=12.5, color="#c9d2dc", linespacing=1.4)
fig.savefig(os.path.join(OUT, "0-cover.png"), facecolor=fig.get_facecolor()); plt.close(fig)
print("cover ok")
