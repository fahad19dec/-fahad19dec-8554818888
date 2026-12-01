"""
XAUUSD "auction" strategy backtest, built from the five order-flow concepts:

  1. Volume profile  -> prior session's POC / value area (VAH, VAL) from volume
  2. Absorption      -> at a value-area edge: heavy volume, long rejection wick,
                        close back inside (sellers/buyers absorbed)
  3. Delta           -> bar delta estimated as volume x close location in range
                        (no true bid/ask delta exists for spot gold)
  4. Balance/imbalance (Auction Market Theory)
                     -> failed auction back into value  = mean reversion to POC
                        acceptance outside value         = trend continuation
  5. Gamma regime    -> no gold options-gamma history available; proxied by the
                        volatility regime (short vs long ATR): calm = "positive
                        gamma" (choppy, fade), expanding = "negative gamma" (trend)

Data: COMEX gold futures (GC=F), hourly bars with exchange volume.
Prices are in $/oz, same as XAUUSD. Results are in R (multiples of risk).
"""
import json
import sys
from dataclasses import dataclass, field, asdict
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")


# ----------------------------------------------------------------- data prep
def load(path):
    df = pd.read_csv(path)
    df.index = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.drop(columns="time").astype(float)
    df = df[(df.high >= df.low) & (df.close > 0)]
    ny = df.index.tz_convert(NY)
    # CME gold trades 18:00-17:00 New York time; a session belongs to the date
    # it ends on.
    df["session"] = (ny + pd.Timedelta(hours=6)).date
    df["ny_hour"] = ny.hour + ny.minute / 60
    # hours since the session opened at 18:00 New York (0..23)
    df["sess_hour"] = (df.ny_hour + 6) % 24
    df["weekday"] = ny.weekday
    return df


def profile(bars, bin_size):
    """Volume profile of a session: POC, VAH, VAL (70% value area).
    Each bar's volume is spread evenly over the price bins it traded through."""
    lo = np.floor(bars.low.min() / bin_size) * bin_size
    hi = np.ceil(bars.high.max() / bin_size) * bin_size
    n = int(round((hi - lo) / bin_size)) + 1
    vol = np.zeros(n)
    for l, h, v in zip(bars.low.values, bars.high.values, bars.volume.values):
        a = int((l - lo) // bin_size)
        b = int((h - lo) // bin_size)
        vol[a:b + 1] += v / (b - a + 1)
    if vol.sum() <= 0:
        return None
    poc = int(np.argmax(vol))
    lo_i = hi_i = poc
    acc = vol[poc]
    target = 0.70 * vol.sum()
    while acc < target and (lo_i > 0 or hi_i < n - 1):
        up = vol[hi_i + 1] if hi_i < n - 1 else -1
        dn = vol[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1; acc += up
        else:
            lo_i -= 1; acc += dn
    mid = lambda i: lo + (i + 0.5) * bin_size
    return {"poc": mid(poc), "vah": lo + (hi_i + 1) * bin_size, "val": lo + lo_i * bin_size}


def prepare(df, bin_size=1.0):
    df = df.copy()
    rng = (df.high - df.low).replace(0, np.nan)
    # 3. estimated delta: + when the bar closes near its high, - near its low
    df["clv"] = ((2 * df.close - df.high - df.low) / rng).fillna(0)
    df["delta"] = df.volume * df.clv
    df["lower_wick"] = ((np.minimum(df.open, df.close) - df.low) / rng).fillna(0)
    df["upper_wick"] = ((df.high - np.maximum(df.open, df.close)) / rng).fillna(0)
    # relative volume vs the median of the same hour over the last 20 sessions
    hour_key = df.index.hour
    df["relvol"] = np.nan
    for h in np.unique(hour_key):
        m = hour_key == h
        med = df.loc[m, "volume"].rolling(20, min_periods=5).median().shift(1)
        df.loc[m, "relvol"] = df.loc[m, "volume"] / med
    tr = np.maximum(df.high - df.low, np.maximum((df.high - df.close.shift()).abs(), (df.low - df.close.shift()).abs()))
    df["atr_h"] = tr.rolling(14).mean()

    sessions = []
    for s, g in df.groupby("session", sort=True):
        if len(g) < 12:
            continue
        p = profile(g, bin_size)
        if p is None:
            continue
        sessions.append({"session": s, "high": g.high.max(), "low": g.low.min(), "close": g.close.iloc[-1], **p})
    S = pd.DataFrame(sessions).set_index("session")
    prev_close = S.close.shift()
    S["tr"] = np.maximum(S.high - S.low, np.maximum((S.high - prev_close).abs(), (S.low - prev_close).abs()))
    S["atr_d10"] = S.tr.rolling(10).mean()
    S["atr_d60"] = S.tr.rolling(60).mean()
    # 5. regime proxy, known at the start of the next session
    S["vol_ratio"] = (S.atr_d10 / S.atr_d60)
    # everything about session k is used during session k+1
    ref = S[["poc", "vah", "val", "vol_ratio", "atr_d10"]].shift(1).add_prefix("prev_")
    ref["prev_close"] = S.close.shift(1)
    df = df.join(ref, on="session")
    return df, S


# ----------------------------------------------------------------- strategy
@dataclass
class Params:
    # which setups trade
    fade: bool = True            # failed auction back into value -> POC
    trend: bool = True           # acceptance outside value -> 2R
    # 2. absorption filter for the fade (volume + rejection wick)
    absorption: bool = True
    relvol_min: float = 1.2
    wick_min: float = 0.35
    # 3. delta filter: the signal bar's estimated delta must agree
    delta_confirm: bool = True
    # 5. regime ("gamma") filter
    regime: bool = True
    calm_max: float = 1.05       # fade only when vol_ratio <= this
    trend_min: float = 0.95      # trend only when vol_ratio >= this
    # risk & trade management
    stop_buf_atr: float = 0.25   # stop beyond the extreme by this x hourly ATR
    min_rr_fade: float = 0.8     # skip fades whose target is closer than 0.8R
    fade_target: str = "poc"     # "poc" or "far" (opposite value-area edge, the 80% rule)
    trend_rr: float = 2.0
    be_at_r: float = 0.0         # move stop to entry after +X R (0 = off)
    min_stop_pct: float = 0.0015 # ignore setups with a stop under 0.15% of price
    max_stop_pct: float = 0.012
    # session timing (New York hours)
    asia: bool = False           # also trade 19:00-03:00 New York (Asian session)
    entry_from: float = 3.0      # London open
    entry_to: float = 13.0       # 1pm New York
    flat_at: float = 15.0        # flat by 3pm New York, no overnight holds
    no_friday_after: float = 11.0
    max_trades_day: int = 2
    cost_per_oz: float = 0.40    # spread + commission + slippage, round trip


@dataclass
class Trade:
    setup: str
    side: int
    entry_time: str
    session: str
    entry: float
    stop: float
    target: float
    exit_time: str = ""
    exit: float = 0.0
    reason: str = ""
    r: float = 0.0


def run(df, p: Params):
    trades = []
    for s, g in df.groupby("session", sort=True):
        g = g.dropna(subset=["prev_poc", "prev_vol_ratio", "atr_h"])
        if g.empty:
            continue
        poc, vah, val = g.prev_poc.iloc[0], g.prev_vah.iloc[0], g.prev_val.iloc[0]
        vr = g.prev_vol_ratio.iloc[0]
        if not (val < poc < vah):
            continue
        n_tr = 0
        below = above = False
        ext_lo, ext_hi = np.inf, -np.inf
        acc_up = acc_dn = 0
        done = set()
        rows = list(g.itertuples())
        i = 0
        while i < len(rows) - 1:
            b = rows[i]
            if b.low < val:
                below = True; ext_lo = min(ext_lo, b.low)
            if b.high > vah:
                above = True; ext_hi = max(ext_hi, b.high)
            acc_up = acc_up + 1 if b.close > vah else 0
            acc_dn = acc_dn + 1 if b.close < val else 0
            in_window = (p.entry_from <= b.ny_hour < p.entry_to or (p.asia and 1 <= b.sess_hour < p.entry_from + 6)) \
                and not (b.weekday == 4 and p.no_friday_after <= b.ny_hour < 18)
            sig = None
            if in_window and n_tr < p.max_trades_day:
                calm_ok = (not p.regime) or vr <= p.calm_max
                trend_ok = (not p.regime) or vr >= p.trend_min
                # ---- fade: failed auction below value, back inside -> POC
                if p.fade and calm_ok and "fade_long" not in done and below and val < b.close < poc:
                    ok = True
                    if p.absorption:
                        ok &= b.relvol >= p.relvol_min and b.lower_wick >= p.wick_min
                    if p.delta_confirm:
                        ok &= b.delta > 0
                    if ok:
                        sig = ("fade_long", 1, ext_lo - p.stop_buf_atr * b.atr_h, poc if p.fade_target == "poc" else vah)
                if sig is None and p.fade and calm_ok and "fade_short" not in done and above and poc < b.close < vah:
                    ok = True
                    if p.absorption:
                        ok &= b.relvol >= p.relvol_min and b.upper_wick >= p.wick_min
                    if p.delta_confirm:
                        ok &= b.delta < 0
                    if ok:
                        sig = ("fade_short", -1, ext_hi + p.stop_buf_atr * b.atr_h, poc if p.fade_target == "poc" else val)
                # ---- trend: two closes accepted outside value
                if sig is None and p.trend and trend_ok and "trend_long" not in done and acc_up == 2:
                    if (not p.delta_confirm) or (rows[i].delta + rows[i - 1].delta) > 0:
                        st = min(rows[i].low, rows[i - 1].low) - p.stop_buf_atr * b.atr_h
                        sig = ("trend_long", 1, st, None)
                if sig is None and p.trend and trend_ok and "trend_short" not in done and acc_dn == 2:
                    if (not p.delta_confirm) or (rows[i].delta + rows[i - 1].delta) < 0:
                        st = max(rows[i].high, rows[i - 1].high) + p.stop_buf_atr * b.atr_h
                        sig = ("trend_short", -1, st, None)
            if sig is None:
                i += 1
                continue
            name, side, stop, target = sig
            nb = rows[i + 1]
            entry = nb.open
            risk = (entry - stop) * side
            if risk <= 0 or risk < p.min_stop_pct * entry or risk > p.max_stop_pct * entry:
                i += 1
                continue
            if target is None:
                target = entry + side * p.trend_rr * risk
            if (target - entry) * side < p.min_rr_fade * risk:
                i += 1
                continue
            done.add(name)
            n_tr += 1
            t = Trade(name, side, str(nb.Index), str(s), entry, stop, target)
            cur_stop = stop
            j = i + 1
            while True:
                c = rows[j]
                if j > i + 1 and c.sess_hour >= p.flat_at + 6:
                    t.exit, t.reason, t.exit_time = c.open, "time", str(c.Index)
                    break
                hit_stop = c.low <= cur_stop if side == 1 else c.high >= cur_stop
                hit_tgt = c.high >= target if side == 1 else c.low <= target
                if hit_stop:  # stop first when both are inside one bar
                    t.exit, t.reason, t.exit_time = cur_stop, ("be" if cur_stop == entry else "stop"), str(c.Index)
                    break
                if hit_tgt:
                    t.exit, t.reason, t.exit_time = target, "target", str(c.Index)
                    break
                if p.be_at_r > 0:
                    fav = (c.high - entry) if side == 1 else (entry - c.low)
                    if fav >= p.be_at_r * risk:
                        cur_stop = entry
                if j == len(rows) - 1:
                    t.exit, t.reason, t.exit_time = c.close, "session_end", str(c.Index)
                    break
                j += 1
            t.r = ((t.exit - entry) * side - p.cost_per_oz) / risk
            trades.append(t)
            i = j + 1
    return trades


# ----------------------------------------------------------------- stats
def stats(trades, risk_pct=0.5):
    if not trades:
        return {"trades": 0}
    T = pd.DataFrame([asdict(t) for t in trades])
    T["entry_time"] = pd.to_datetime(T.entry_time)
    T["pnl_pct"] = T.r * risk_pct
    eq = T.pnl_pct.cumsum()
    dd = (eq - eq.cummax().clip(lower=0)).min()
    daily = T.groupby("session").pnl_pct.sum()
    T["month"] = T.entry_time.dt.strftime("%Y-%m")
    monthly = T.groupby("month").pnl_pct.sum()
    wins, losses = T.r[T.r > 0], T.r[T.r <= 0]
    streak = cur = 0
    for r in T.r:
        cur = cur + 1 if r <= 0 else 0
        streak = max(streak, cur)
    months = max(1, len(pd.period_range(T.entry_time.min().strftime("%Y-%m"), T.entry_time.max().strftime("%Y-%m"), freq="M")))
    return {
        "trades": int(len(T)),
        "win_rate_pct": round(100 * len(wins) / len(T), 1),
        "avg_win_R": round(wins.mean(), 2) if len(wins) else 0,
        "avg_loss_R": round(losses.mean(), 2) if len(losses) else 0,
        "expectancy_R": round(T.r.mean(), 3),
        "profit_factor": round(wins.sum() / -losses.sum(), 2) if losses.sum() < 0 else None,
        "total_return_pct": round(eq.iloc[-1], 2),
        "avg_month_pct": round(eq.iloc[-1] / months, 2),
        "max_drawdown_pct": round(dd, 2),
        "worst_day_pct": round(daily.min(), 2),
        "worst_month_pct": round(monthly.min(), 2),
        "positive_months": f"{int((monthly > 0).sum())}/{len(monthly)}",
        "longest_losing_streak": int(streak),
        "trades_per_month": round(len(T) / months, 1),
        "by_setup": {k: {"n": int(len(v)), "win%": round(100 * (v.r > 0).mean(), 1), "expR": round(v.r.mean(), 3)} for k, v in T.groupby("setup")},
    }


def funded_sim(trades, sessions, risk_pct=0.5, days=14, target=5.0, dll=5.0, mll=10.0, min_days=3):
    """FundedNext free-trial style: start on every session, run 14 calendar days."""
    if not trades:
        return {}
    T = pd.DataFrame([asdict(t) for t in trades])
    T["d"] = pd.to_datetime(T.session)
    T["pnl"] = T.r * risk_pct
    res = {"pass": 0, "fail": 0, "neither": 0}
    starts = pd.to_datetime(pd.Series(sessions))
    for st in starts:
        w = T[(T.d >= st) & (T.d < st + pd.Timedelta(days=days))]
        eq, outcome, tdays = 0.0, "neither", set()
        for d, g in w.groupby("d", sort=True):
            day = 0.0
            for x in g.pnl:
                day += x; eq += x
                if day <= -dll or eq <= -mll:
                    outcome = "fail"; break
            tdays.add(d)
            if outcome == "fail":
                break
            if eq >= target and len(tdays) >= min_days:
                outcome = "pass"; break
        res[outcome] += 1
    n = sum(res.values())
    return {k: round(100 * v / n, 1) for k, v in res.items()} | {"windows": n}


if __name__ == "__main__":
    path = sys.argv[1]
    df, S = prepare(load(path))
    print(json.dumps(stats(run(df, Params())), indent=1, default=str))
