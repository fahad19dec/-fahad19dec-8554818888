"""
Intraday XAUUSD auction strategies on 5-minute data (15-minute signals).

Data: XAUUSD 5m bars with tick volume, in MT5 server time (GMT+2/+3), where
the trading day runs 00:00-24:00 server = 17:00-17:00 New York (NY = server - 7h).

Reference levels (the video's concepts at intraday scale):
  pd   prior day's volume profile: POC, VAH, VAL (70%)
  asia Asian session (17:00-03:00 NY) volume profile: POC, VAH, VAL
  ib   New York initial balance: 08:30-09:30 NY high / low / mid
For each level:
  fade      failed auction: trade beyond the level, 15m close back inside -> target the POC/mid
  breakout  acceptance: two 15m closes beyond the level with estimated delta agreeing -> 1.5R
"""
import sys
from dataclasses import dataclass, asdict, field

import numpy as np
import pandas as pd

NY_OFFSET = 7


def load(path, start="2017-01-01", end=None):
    df = pd.read_csv(path, sep=";")
    df["t"] = pd.to_datetime(df.Date, format="%Y.%m.%d %H:%M")
    df = df[df.t >= start]
    if end:
        df = df[df.t < end]
    df = df.rename(columns=str.lower)[["t", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
    return df


def load_yahoo(path):
    """Yahoo GC=F 5m csv (UTC epoch) -> same layout in NY+7 'server' time."""
    from zoneinfo import ZoneInfo
    y = pd.read_csv(path)
    t = pd.to_datetime(y.time, unit="s", utc=True).dt.tz_convert(ZoneInfo("America/New_York")).dt.tz_localize(None)
    y["t"] = t + pd.Timedelta(hours=NY_OFFSET)
    return y[["t", "open", "high", "low", "close", "volume"]].reset_index(drop=True)


def profile(lo_arr, hi_arr, vol_arr, bin_size, pct=0.70):
    lo = np.floor(lo_arr.min() / bin_size) * bin_size
    hi = np.ceil(hi_arr.max() / bin_size) * bin_size
    n = int(round((hi - lo) / bin_size)) + 1
    vol = np.zeros(n)
    a = ((lo_arr - lo) // bin_size).astype(int)
    b = ((hi_arr - lo) // bin_size).astype(int)
    for i in range(len(a)):
        vol[a[i]:b[i] + 1] += vol_arr[i] / (b[i] - a[i] + 1)
    if vol.sum() <= 0:
        return None
    poc = int(np.argmax(vol)); l = h = poc; acc = vol[poc]; tgt = pct * vol.sum()
    while acc < tgt and (l > 0 or h < n - 1):
        up = vol[h + 1] if h < n - 1 else -1
        dn = vol[l - 1] if l > 0 else -1
        if up >= dn: h += 1; acc += up
        else: l -= 1; acc += dn
    return lo + (poc + 0.5) * bin_size, lo + (h + 1) * bin_size, lo + l * bin_size  # poc, vah, val


@dataclass
class P:
    setups: tuple = ("pd_fade", "asia_fade", "ib_fade")
    delta_confirm: bool = False
    absorption: bool = False
    relvol_min: float = 1.3
    wick_min: float = 0.4
    stop_buf_atr: float = 0.5      # x ATR(14) of 15m bars
    min_rr: float = 0.8
    breakout_rr: float = 1.5
    min_stop_pct: float = 0.08     # % of price
    max_stop_pct: float = 0.6
    window_from: float = 3.0       # NY hours
    window_to: float = 13.0
    flat_at: float = 15.0
    friday_cutoff: float = 11.0
    max_trades_day: int = 4
    max_per_setup_side: int = 1
    cost: float = 0.40             # $/oz round trip: spread + commission + slippage
    tf: int = 15                   # signal bar size, minutes


@dataclass
class Trade:
    day: str
    setup: str
    side: int
    entry_time: str
    entry: float
    stop: float
    target: float
    exit_time: str = ""
    exit: float = 0.0
    reason: str = ""
    r: float = 0.0


def prepare(df):
    df = df.copy()
    df["day"] = df.t.dt.date
    ny = df.t - pd.Timedelta(hours=NY_OFFSET)
    df["nyh"] = ny.dt.hour + ny.dt.minute / 60
    df["wd"] = ny.dt.weekday
    return df


def bars15(g, tf=15):
    """Signal bars (default 15 minutes) from one day's 5-minute bars (server clock)."""
    k = g.set_index("t").resample(f"{tf}min", label="left", closed="left")
    b = pd.DataFrame({"open": k.open.first(), "high": k.high.max(), "low": k.low.min(),
                      "close": k.close.last(), "volume": k.volume.sum()}).dropna()
    b["nyh"] = ((b.index - pd.Timedelta(hours=NY_OFFSET)).hour + b.index.minute / 60).values
    rng = (b.high - b.low).replace(0, np.nan)
    b["delta"] = (b.volume * (2 * b.close - b.high - b.low) / rng).fillna(0)
    b["lw"] = ((np.minimum(b.open, b.close) - b.low) / rng).fillna(0)
    b["uw"] = ((b.high - np.maximum(b.open, b.close)) / rng).fillna(0)
    return b


def run(df, p: P, verbose=False):
    trades = []
    days = list(df.groupby("day", sort=True))
    prev = None
    atr_hist = []          # rolling 15m true ranges across days
    relvol_hist = {}       # same-time-of-day 15m volume history
    for d, g in days:
        b = bars15(g, p.tf)
        if len(b) < 40 * 15 // p.tf:
            prev = (g, b); continue
        # ATR(14) on 15m bars, carried across days
        tr = np.maximum(b.high - b.low, np.maximum((b.high - b.close.shift().fillna(b.open)).abs(), (b.low - b.close.shift().fillna(b.open)).abs())).values
        atr_full = pd.Series(np.concatenate([atr_hist[-14:], tr])).rolling(14).mean().values[len(atr_hist[-14:]):]
        atr_hist = (atr_hist + list(tr))[-50:]
        key = b.index.strftime("%H:%M")
        rv = np.array([b.volume.iloc[i] / np.median(relvol_hist[k]) if k in relvol_hist and len(relvol_hist[k]) >= 5 else np.nan for i, k in enumerate(key)])
        for i, k in enumerate(key):
            relvol_hist.setdefault(k, []).append(b.volume.iloc[i]); relvol_hist[k] = relvol_hist[k][-20:]
        price = b.close.iloc[0]
        bin_size = max(0.1, round(price * 0.0002, 2))
        levels = {}
        if prev is not None and "pd" in "".join(p.setups):
            pg = prev[0]
            pr = profile(pg.low.values, pg.high.values, pg.volume.values.astype(float), bin_size)
            if pr: levels["pd"] = {"poc": pr[0], "hi": pr[1], "lo": pr[2], "from": p.window_from}
        asia = g[g.nyh >= 17] if False else g[(g.nyh < 3) | (g.nyh >= 17)]
        if len(asia) >= 60:
            pr = profile(asia.low.values, asia.high.values, asia.volume.values.astype(float), bin_size)
            if pr: levels["asia"] = {"poc": pr[0], "hi": pr[1], "lo": pr[2], "from": max(3.0, p.window_from)}
        ibb = g[(g.nyh >= 8.5) & (g.nyh < 9.5)]
        if len(ibb) >= 10:
            levels["ib"] = {"poc": (ibb.high.max() + ibb.low.min()) / 2, "hi": ibb.high.max(), "lo": ibb.low.min(), "from": 9.5}
        prev = (g, b)

        # 5m arrays for exits
        g5 = g.reset_index(drop=True)
        t5 = g5.t.values; h5 = g5.high.values; l5 = g5.low.values; o5 = g5.open.values; c5 = g5.close.values; ny5 = g5.nyh.values
        wd = g5.wd.iloc[0]

        state = {lv: {"below": False, "above": False, "ext_lo": np.inf, "ext_hi": -np.inf, "acc_up": 0, "acc_dn": 0} for lv in levels}
        counts = {}
        n_tr = 0
        busy_until = None
        B = b.reset_index()
        for i in range(len(B) - 1):
            r = B.iloc[i]
            for lv, L in levels.items():
                if r.nyh < L["from"]:
                    continue
                s = state[lv]
                if r.low < L["lo"]: s["below"] = True; s["ext_lo"] = min(s["ext_lo"], r.low)
                if r.high > L["hi"]: s["above"] = True; s["ext_hi"] = max(s["ext_hi"], r.high)
                s["acc_up"] = s["acc_up"] + 1 if r.close > L["hi"] else 0
                s["acc_dn"] = s["acc_dn"] + 1 if r.close < L["lo"] else 0
            if busy_until is not None and B.t.iloc[i + 1] <= busy_until:
                continue
            if not (p.window_from <= r.nyh < p.window_to) or (wd == 4 and r.nyh >= p.friday_cutoff) or n_tr >= p.max_trades_day:
                continue
            atr = atr_full[i]
            if not np.isfinite(atr):
                continue
            sig = None
            for lv, L in levels.items():
                if r.nyh < L["from"]:
                    continue
                s = state[lv]
                for kind in ("fade", "breakout"):
                    name = f"{lv}_{kind}"
                    if name not in p.setups:
                        continue
                    for side in (1, -1):
                        if counts.get((name, side), 0) >= p.max_per_setup_side:
                            continue
                        if kind == "fade":
                            if side == 1 and not (s["below"] and L["lo"] < r.close < L["poc"]): continue
                            if side == -1 and not (s["above"] and L["poc"] < r.close < L["hi"]): continue
                            if p.delta_confirm and r.delta * side <= 0: continue
                            if p.absorption and not ((rv[i] >= p.relvol_min) and ((r.lw if side == 1 else r.uw) >= p.wick_min)): continue
                            stop = (s["ext_lo"] - p.stop_buf_atr * atr) if side == 1 else (s["ext_hi"] + p.stop_buf_atr * atr)
                            sig = (name, side, stop, L["poc"])
                        else:
                            acc = s["acc_up"] if side == 1 else s["acc_dn"]
                            if acc != 2: continue
                            dsum = B.delta.iloc[i] + B.delta.iloc[i - 1]
                            if dsum * side <= 0: continue
                            ext = min(B.low.iloc[i], B.low.iloc[i - 1]) if side == 1 else max(B.high.iloc[i], B.high.iloc[i - 1])
                            stop = ext - side * p.stop_buf_atr * atr
                            sig = (name, side, stop, None)
                        break
                    if sig: break
                if sig: break
            if not sig:
                continue
            name, side, stop, target = sig
            et = B.t.iloc[i + 1]
            j0 = np.searchsorted(t5, np.datetime64(et))
            if j0 >= len(t5):
                continue
            entry = o5[j0]
            risk = (entry - stop) * side
            if risk <= 0 or risk < p.min_stop_pct / 100 * entry or risk > p.max_stop_pct / 100 * entry:
                continue
            if target is None:
                target = entry + side * p.breakout_rr * risk
            if (target - entry) * side < p.min_rr * risk:
                continue
            counts[(name, side)] = counts.get((name, side), 0) + 1
            n_tr += 1
            tr_ = Trade(str(d), name, side, str(t5[j0])[:16], entry, stop, target)
            j = j0
            while True:
                if ny5[j] >= p.flat_at and j > j0:
                    tr_.exit, tr_.reason = o5[j], "time"; break
                hs = l5[j] <= stop if side == 1 else h5[j] >= stop
                ht = h5[j] >= target if side == 1 else l5[j] <= target
                if hs:
                    tr_.exit, tr_.reason = stop, "stop"; break
                if ht:
                    tr_.exit, tr_.reason = target, "target"; break
                if j == len(t5) - 1:
                    tr_.exit, tr_.reason = c5[j], "day_end"; break
                j += 1
            tr_.exit_time = str(t5[j])[:16]
            tr_.r = ((tr_.exit - entry) * side - p.cost) / risk
            trades.append(tr_)
            busy_until = pd.Timestamp(t5[j])
    return trades


def stats(trades, risk_pct=1.0):
    if not trades:
        return {"trades": 0}
    T = pd.DataFrame([asdict(t) for t in trades])
    T["pnl"] = T.r * risk_pct
    eq = T.pnl.cumsum()
    dd = (eq - eq.cummax().clip(lower=0)).min()
    daily = T.groupby("day").pnl.sum()
    T["m"] = T.day.str[:7]
    monthly = T.groupby("m").pnl.sum()
    n_months = len(pd.period_range(T.day.min()[:7], T.day.max()[:7], freq="M"))
    wins = T.r[T.r > 0]; losses = T.r[T.r <= 0]
    streak = cur = 0
    for x in T.r:
        cur = cur + 1 if x <= 0 else 0; streak = max(streak, cur)
    return {
        "trades": len(T), "per_month": round(len(T) / n_months, 1),
        "win%": round(100 * len(wins) / len(T), 1),
        "avgW": round(wins.mean(), 2) if len(wins) else 0, "avgL": round(losses.mean(), 2) if len(losses) else 0,
        "expR": round(T.r.mean(), 3),
        "PF": round(wins.sum() / -losses.sum(), 2) if losses.sum() < 0 else None,
        "ret%": round(eq.iloc[-1], 1), "month%": round(eq.iloc[-1] / n_months, 2),
        "maxDD%": round(dd, 1), "worst_day%": round(daily.min(), 2), "worst_month%": round(monthly.min(), 1),
        "pos_months": f"{int((monthly > 0).sum())}/{len(monthly)}", "lose_streak": streak,
    }


def by_setup(trades):
    T = pd.DataFrame([asdict(t) for t in trades])
    return T.groupby("setup").r.agg(n="count", win=lambda x: round((x > 0).mean() * 100, 1), expR="mean").round(3)
