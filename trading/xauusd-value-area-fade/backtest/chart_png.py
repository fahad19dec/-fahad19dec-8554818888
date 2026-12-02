"""One tall chart image of the XAUUSD backtest statistics (phone-friendly)."""
import json, sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import gridspec
import matplotlib.dates as mdates

DATA, OUT = sys.argv[1], sys.argv[2]
L = lambda n: json.load(open(f"{DATA}/{n}.json"))["rows"]
summary, equity, yearly, intraday, momentum = (L(n) for n in ("summary", "equity", "yearly", "intraday", "momentum"))

INK, INK2, GRID, BG = "#191919", "#666666", "#e6e6e6", "#ffffff"
SPOT, FUT, LOSS = "#257de0", "#00b894", "#ec4647"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False, "figure.facecolor": BG, "axes.facecolor": BG})

sign = lambda v, d=2: (f"+{v:.{d}f}" if v > 0 else f"{v:.{d}f}").replace("-", "−")
fut, spot = summary[0], summary[1]

fig = plt.figure(figsize=(7.2, 17.2))
gs = gridspec.GridSpec(6, 1, height_ratios=[0.62, 0.85, 2.3, 1.9, 2.5, 1.5], hspace=0.62, left=0.1, right=0.95, top=0.975, bottom=0.058)

# --- title + finding
ax = fig.add_subplot(gs[0]); ax.axis("off")
ax.text(0, 1.0, "XAUUSD strategy backtest", fontsize=20, weight="bold", va="top")
ax.text(0, 0.52, f"On 9 years of spot gold the hourly value-area fade won {spot['win_rate']:.1f}% of\n"
                 f"{spot['trades']} trades (profit factor {spot['profit_factor']:.2f}). Its {fut['profit_factor']:.2f} on gold futures\n"
                 f"in 2024–2026 didn't hold up, and an intraday rebuild lost money too.",
        fontsize=11, color=INK, va="top", linespacing=1.45)

# --- KPI row
ax = fig.add_subplot(gs[1]); ax.axis("off")
kpis = [("Trades", f"{spot['trades']:,}", f"{fut['trades']}", None),
        ("Win rate", f"{spot['win_rate']:.1f}%", f"{fut['win_rate']:.1f}%", None),
        ("Avg per trade", sign(spot["avg_r"]) + "R", sign(fut["avg_r"]) + "R", spot["avg_r"] > 0),
        ("Profit factor", f"{spot['profit_factor']:.2f}", f"{fut['profit_factor']:.2f}", spot["profit_factor"] >= 1)]
ax.text(0, 1.08, "Spot XAUUSD 2017–2025 (futures 2024–2026 below each)", fontsize=9.5, color=INK2, va="bottom", transform=ax.transAxes)
for i, (lab, v, f, good) in enumerate(kpis):
    x = i * 0.25
    ax.text(x, 0.82, lab, fontsize=9.5, color=INK2, transform=ax.transAxes)
    ax.text(x, 0.3, v, fontsize=19, weight="bold", transform=ax.transAxes,
            color=INK if good is None else ("#008a17" if good else "#c62828"))
    ax.text(x, -0.05, f"Futures: {f}", fontsize=8.5, color=INK2, transform=ax.transAxes)

# --- running total
ax = fig.add_subplot(gs[2])
ax.set_title("Running total: up on futures, down on spot gold", loc="left", fontsize=12.5, weight="bold", pad=22)
ax.text(0, 1.02, "Cumulative result of every trade, in R (1R = the amount risked on one trade)", transform=ax.transAxes, fontsize=9, color=INK2)
for name, col in (("Spot XAUUSD 2017–2025", SPOT), ("Gold futures 2024–2026", FUT)):
    pts = [r for r in equity if r["series"] == name]
    xs = [datetime.strptime(r["date"], "%Y-%m-%d") for r in pts]; ys = [r["cum_r"] for r in pts]
    ax.plot(xs, ys, color=col, lw=2, label=name)
    ax.annotate(f"{name.split(' 20')[0]}\n{sign(ys[-1], 1)}R", (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9, color=INK, weight="bold")
ax.axhline(0, color="#999999", lw=1, ls=(0, (3, 3)))
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.yaxis.set_major_formatter(lambda v, _: sign(v, 0) + "R" if v else "0")
ax.tick_params(length=0); ax.set_xlim(right=datetime(2028, 3, 1))
ax.legend(loc="lower left", frameon=False, fontsize=9)

# --- by year
ax = fig.add_subplot(gs[3])
ax.set_title("Average result per trade, by year (spot XAUUSD)", loc="left", fontsize=12.5, weight="bold", pad=22)
ax.text(0, 1.02, f"Only 2025 was clearly positive; 2018 ended near breakeven", transform=ax.transAxes, fontsize=9, color=INK2)
ys = [r["avg_r"] for r in yearly]; xs = [r["year"] for r in yearly]
bars = ax.bar(xs, ys, color=[SPOT if v > 0 else LOSS for v in ys], width=0.62, edgecolor=BG, linewidth=2)
for x, v in zip(xs, ys):
    ax.text(x, v + (0.015 if v >= 0 else -0.015), sign(v), ha="center", va="bottom" if v >= 0 else "top", fontsize=8.5, color=INK)
ax.axhline(0, color="#999999", lw=1)
ax.set_ylim(min(ys) * 1.35, max(ys) * 1.6); ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.yaxis.set_major_formatter(lambda v, _: sign(v, 1) + "R" if v else "0"); ax.tick_params(length=0)

# --- intraday setups
ax = fig.add_subplot(gs[4])
ax.set_title("Intraday rebuild: every setup below breakeven", loc="left", fontsize=12.5, weight="bold", pad=22)
ax.text(0, 1.02, "Profit factor on 15-minute signals, 2017–2021. Above 1.0 would make money", transform=ax.transAxes, fontsize=9, color=INK2)
rows = list(reversed(intraday))
names = [r["setup"] for r in rows]; pf = [r["profit_factor"] for r in rows]
ys_ = [i * 1.6 for i in range(len(rows))]
ax.barh(ys_, pf, color=LOSS, height=0.62, edgecolor=BG, linewidth=2)
for y_, r in zip(ys_, rows):
    ax.text(0, y_ + 0.42, f"{r['setup']}:  PF {r['profit_factor']:.2f} · {r['win_rate']:.0f}% wins · {r['per_month']:.0f} trades/month",
            fontsize=9.5, color=INK, va="bottom")
ax.set_yticks([]); ax.set_ylim(-0.6, ys_[-1] + 1.1)
ax.axvline(1.0, color=INK2, lw=1.2, ls=(0, (3, 3)))
ax.set_xticks([0, 0.5, 1.0]); ax.set_xticklabels(["0", "0.5", "1.0 = breakeven"])
ax.set_xlim(0, 1.32); ax.tick_params(length=0); ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.spines["bottom"].set_visible(False)

# --- momentum
ax = fig.add_subplot(gs[5])
ax.set_title("Morning direction predicts the afternoon about half the time", loc="left", fontsize=12.5, weight="bold", pad=22)
ax.text(0, 1.02, "Days the move to 10:00 New York and the move from 10:00 to 15:00 went the same way", transform=ax.transAxes, fontsize=9, color=INK2)
xs = [r["year"] for r in momentum]; ys = [r["same_direction_pct"] for r in momentum]
ax.axhline(50, color=INK2, lw=1.2, ls=(0, (3, 3)))
ax.text(6.5, 50.5, "coin flip", ha="center", va="bottom", fontsize=8.5, color=INK2)
ax.scatter(xs, ys, s=70, color=SPOT, edgecolor=BG, linewidth=2, zorder=3)
for x, v in zip(xs, ys):
    ax.text(x, v + 1.3, f"{v:.0f}%", ha="center", fontsize=8.5, color=INK)
ax.set_ylim(40, 62); ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%"); ax.tick_params(length=0)
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)

fig.text(0.1, 0.008, "Costs: $0.40/oz per trade (spread, commission, slippage).\n"
                     "Spot: XAUUSD 5-min bars with tick volume, Jan 2017 – Dec 2025. Futures: COMEX GC=F hourly, Oct 2024 – Dec 2026.\n"
                     "Backtest results, not a forecast. Not financial advice.",
         fontsize=7.5, color=INK2, va="bottom")
fig.savefig(OUT, dpi=200)
print("saved", OUT)
