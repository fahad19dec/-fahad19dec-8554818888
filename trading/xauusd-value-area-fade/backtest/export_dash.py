"""Export the XAUUSD backtest statistics as dashboard datasets: {rows, meta} JSON files.

Usage: python3 export_dash.py <algo dir> <gc trades csv> <xau hourly csv> <xau 5m csv.gz> <out dir>
"""
import json, os, sys
from dataclasses import replace, asdict

import numpy as np
import pandas as pd

ALGO, GC_TRADES, XAU_1H, XAU_5M, OUT = sys.argv[1:6]
sys.path.insert(0, ALGO)
import backtest as bt
import intraday as it

CODE = open(os.path.abspath(__file__)).read()
os.makedirs(OUT, exist_ok=True)


def write(name, rows, inputs):
    meta = [{"label": "export_dash.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Strategy code", "value": "backtest.py, intraday.py (trading/xauusd-value-area-fade/backtest in the repo)"},
            {"label": "Input", "value": inputs},
            {"label": "Costs", "value": "$0.40/oz round trip charged on every trade (spread, commission, slippage)"}]
    with open(f"{OUT}/{name}.json", "w") as f:
        json.dump({"rows": rows, "meta": meta}, f, separators=(",", ":"))
    print(name, len(rows), "rows")


def pf(r):
    w, l = r[r > 0].sum(), -r[r <= 0].sum()
    return round(float(w / l), 2) if l > 0 else None


def summarize(label, data, period, r):
    return {"test": label, "data": data, "period": period, "trades": int(len(r)),
            "win_rate": round(float((r > 0).mean() * 100), 1), "avg_r": round(float(r.mean()), 3),
            "profit_factor": pf(r), "total_r": round(float(r.sum()), 1)}


# --- the hourly value-area fade: futures 2024-2026 (as delivered) vs spot XAUUSD 2017-2025
FINAL = replace(bt.Params(), trend=False, regime=False, absorption=False, delta_confirm=False, stop_buf_atr=0.5)
gc = pd.read_csv(GC_TRADES)
gc["date"] = pd.to_datetime(gc.entry_time, utc=True).dt.strftime("%Y-%m-%d")
xdf, _ = bt.prepare(bt.load(XAU_1H))
xau = pd.DataFrame([asdict(t) for t in bt.run(xdf, FINAL)])
xau["date"] = pd.to_datetime(xau.entry_time, utc=True).dt.strftime("%Y-%m-%d")
xau = xau[xau.date >= "2017-01-01"]
xau_c = pd.DataFrame([asdict(t) for t in bt.run(xdf, replace(FINAL, delta_confirm=True))])
xau_c = xau_c[pd.to_datetime(xau_c.entry_time, utc=True).dt.strftime("%Y-%m-%d") >= "2017-01-01"]

write("summary", [
    summarize("Gold futures, as first tested", "COMEX gold futures (GC=F), hourly, exchange volume", "Oct 2024 – Dec 2026", gc.r),
    summarize("Spot XAUUSD, same code", "XAUUSD 5-minute bars with tick volume, built into hourly", "Jan 2017 – Dec 2025", xau.r),
    summarize("Spot XAUUSD, with delta filter", "XAUUSD 5-minute bars with tick volume, built into hourly", "Jan 2017 – Dec 2025", xau_c.r),
], "Gold futures: Yahoo Finance GC=F hourly. Spot: Hugging Face dataset emjeh/xauusddatam5 (XAU_5m_data.csv.gz).")

eq = []
for series, T in (("Gold futures 2024–2026", gc), ("Spot XAUUSD 2017–2025", xau)):
    cum = 0.0
    for d, r in zip(T.date, T.r):
        cum += r
        eq.append({"series": series, "date": d, "r": round(float(r), 3), "cum_r": round(cum, 2)})
write("equity", eq, "Every trade of the hourly fade (main version) in each data set, in date order.")

xau["year"] = xau.date.str[:4]
write("yearly", [{"year": y, "trades": int(len(g)), "win_rate": round(float((g.r > 0).mean() * 100), 1),
                  "avg_r": round(float(g.r.mean()), 3), "total_r": round(float(g.r.sum()), 1)}
                 for y, g in xau.groupby("year")], "Spot XAUUSD trades of the hourly fade (main version), by year.")

# --- intraday rebuild: each setup alone on the 2017-2021 training years, 15-minute signals
train = it.prepare(it.load(XAU_5M, "2017-01-01", "2022-01-01"))
names = {"pd_fade": "Prior-day value area, fade", "pd_breakout": "Prior-day value area, breakout",
         "asia_fade": "Asian value area, fade", "asia_breakout": "Asian value area, breakout",
         "ib_fade": "NY initial balance, fade", "ib_breakout": "NY initial balance, breakout"}
rows = []
for key, label in names.items():
    T = pd.DataFrame([asdict(t) for t in it.run(train, replace(it.P(), setups=(key,)))])
    months = len(pd.period_range(T.day.min()[:7], T.day.max()[:7], freq="M"))
    rows.append({"setup": label, **{k: v for k, v in summarize(label, "", "", T.r).items() if k in ("trades", "win_rate", "avg_r", "profit_factor")},
                 "per_month": round(len(T) / months, 1)})
write("intraday", rows, "Spot XAUUSD 5-minute bars, Jan 2017 – Dec 2021 (training years); 15-minute signals, 5-minute exits, flat by 15:00 New York.")

# --- intraday momentum: does the move to 10:00 New York predict 10:00 -> 15:00?
raw = pd.read_csv(XAU_5M, sep=";"); raw["t"] = pd.to_datetime(raw.Date, format="%Y.%m.%d %H:%M")
raw = raw[raw.t >= "2017-01-01"].set_index("t")
h = raw.Close.resample("60min").last().dropna()
s = pd.DataFrame({"c": h.values, "nyh": (h.index - pd.Timedelta(hours=7)).hour, "day": h.index.date})
X = pd.concat({"open": s[s.nyh == 18].groupby("day").c.first(), "m": s[s.nyh == 9].groupby("day").c.last(),
               "a": s[s.nyh == 14].groupby("day").c.last()}, axis=1).dropna()
X["year"] = pd.to_datetime(X.index).year
rows = []
for y, g in X.groupby("year"):
    first, last = g.m - g.open, g.a - g.m
    rows.append({"year": str(y), "days": int(len(g)), "same_direction_pct": round(float((np.sign(first) == np.sign(last)).mean() * 100), 1),
                 "correlation": round(float(first.corr(last)), 3)})
write("momentum", rows, "Spot XAUUSD hourly closes: session open (18:00 New York) to 10:00, versus 10:00 to 15:00, each trading day.")
