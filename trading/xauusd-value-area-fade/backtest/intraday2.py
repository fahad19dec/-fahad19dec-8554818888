"""
Trend-filtered intraday XAUUSD setups (fast engine).

Data: XAUUSD 5m bars with tick volume, MT5 server time (NY+7); day = server day.
Signals on 15-minute closes, entries at the next 15-minute open, exits on 5-minute bars,
flat by 15:00 New York, max 2 trades a day, one position at a time.

Trend filter (the bigger auction): the prior close vs its N-day moving average of daily
closes, known before the day starts. Long setups only in an uptrend, shorts only in a
downtrend ("none" = both directions, as a control).

Setups (each mirrored for shorts):
  asia_bo     15m close beyond the Asian session high, stop at the Asian midpoint
  ib_bo       15m close beyond the NY initial balance (08:30-09:30) high, stop at its midpoint
  pd_bo       15m close beyond the prior day's value-area high (acceptance), stop at its POC
  pd_reclaim  price trades below the prior day's VAL, a 15m close back above it (failed
              auction against the trend), stop below the day's low - 0.5 ATR
  hold        benchmark: enter at 03:00 NY in the trend direction, exit at 15:00 NY
Targets are RR x risk, or the 15:00 exit.
"""
import numpy as np
import pandas as pd

NY = 7


def profile(lo_arr, hi_arr, vol_arr, bin_size, pct=0.70):
    lo = np.floor(lo_arr.min() / bin_size) * bin_size
    hi = np.ceil(hi_arr.max() / bin_size) * bin_size
    n = int(round((hi - lo) / bin_size)) + 1
    vol = np.zeros(n)
    a = ((lo_arr - lo) // bin_size).astype(int)
    b = ((hi_arr - lo) // bin_size).astype(int)
    for i in range(len(a)):
        vol[a[i]:b[i] + 1] += vol_arr[i] / (b[i] - a[i] + 1)
    poc = int(np.argmax(vol)); l = h = poc; acc = vol[poc]; tgt = pct * vol.sum()
    while acc < tgt and (l > 0 or h < n - 1):
        up = vol[h + 1] if h < n - 1 else -1
        dn = vol[l - 1] if l > 0 else -1
        if up >= dn: h += 1; acc += up
        else: l -= 1; acc += dn
    return lo + (poc + 0.5) * bin_size, lo + (h + 1) * bin_size, lo + l * bin_size


def build(path, start="2016-06-01"):
    df = pd.read_csv(path, sep=";")
    df["t"] = pd.to_datetime(df.Date, format="%Y.%m.%d %H:%M")
    df = df[df.t >= start].reset_index(drop=True)
    df["day"] = df.t.dt.date
    ny = df.t - pd.Timedelta(hours=NY)
    df["nyh"] = ny.dt.hour + ny.dt.minute / 60
    df["wd"] = ny.dt.weekday
    days = []
    closes = []
    prev = None
    trs = []
    for d, g in df.groupby("day", sort=True):
        if len(g) < 150:
            continue
        o, h, l, c, v, nyh = (g[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume", "nyh"))
        # 15m bars: group 5m bars by floor(minutes/15)
        mins = (g.t.dt.hour * 60 + g.t.dt.minute).to_numpy()
        key = mins // 15
        starts = np.r_[0, np.flatnonzero(np.diff(key)) + 1]
        ends = np.r_[starts[1:], len(key)]
        B = {"o": o[starts], "h": np.maximum.reduceat(h, starts), "l": np.minimum.reduceat(l, starts),
             "c": c[ends - 1], "v": np.add.reduceat(v, starts), "nyh": nyh[starts], "next5": ends}
        tr = B["h"] - B["l"]
        trs = (trs + list(tr))[-200:]
        atr = pd.Series(trs).rolling(14).mean().to_numpy()[-len(tr):]
        price = c[0]
        bins = max(0.1, round(price * 0.0002, 2))
        asia = (nyh < 3) | (nyh >= 17)
        ib = (nyh >= 8.5) & (nyh < 9.5)
        ref = {}
        if asia.sum() >= 60:
            ref["asia_hi"], ref["asia_lo"] = h[asia].max(), l[asia].min()
            ref["asia_mid"] = (ref["asia_hi"] + ref["asia_lo"]) / 2
        if ib.sum() >= 10:
            ref["ib_hi"], ref["ib_lo"] = h[ib].max(), l[ib].min()
            ref["ib_mid"] = (ref["ib_hi"] + ref["ib_lo"]) / 2
        if prev is not None:
            ref["pd_poc"], ref["pd_vah"], ref["pd_val"] = profile(prev["l"], prev["h"], prev["v"], bins)
        sma = {n: (np.mean(closes[-n:]) if len(closes) >= n else np.nan) for n in (20, 50, 100)}
        days.append({"day": d, "wd": int(g.wd.iloc[0]), "o5": o, "h5": h, "l5": l, "c5": c, "ny5": nyh,
                     "B": B, "atr": atr, "ref": ref, "prev_close": closes[-1] if closes else np.nan, "sma": sma})
        closes.append(c[-1])
        prev = {"l": l, "h": h, "v": v}
    return days


def trend_of(day, n):
    if n == 0:
        return 0
    s = day["sma"][n]
    if not np.isfinite(s) or not np.isfinite(day["prev_close"]):
        return None
    return 1 if day["prev_close"] > s else -1


def run(days, setup, trend_n=50, rr=2.0, cost=0.40, win_from=3.0, win_to=11.0, flat_at=15.0,
        min_stop_pct=0.08, max_stop_pct=0.8, max_day=2, friday_cut=11.0):
    out = []
    for D in days:
        tr = trend_of(D, trend_n)
        if tr is None:
            continue
        sides = (1, -1) if tr == 0 else (tr,)
        R = D["ref"]; B = D["B"]; ny = B["nyh"]
        need = {"asia_bo": "asia_hi", "ib_bo": "ib_hi", "pd_bo": "pd_vah", "pd_reclaim": "pd_val", "hold": None}[setup]
        if need and need not in R:
            continue
        used = set(); n_tr = 0; busy = -1
        lo_sofar, hi_sofar = np.inf, -np.inf
        below = above = False
        for i in range(len(ny) - 1):
            lo_sofar = min(lo_sofar, B["l"][i]); hi_sofar = max(hi_sofar, B["h"][i])
            if setup == "pd_reclaim" and ny[i] >= win_from:
                if B["l"][i] < R["pd_val"]: below = True
                if B["h"][i] > R["pd_vah"]: above = True
            if B["next5"][i] <= busy or n_tr >= max_day:
                continue
            if not (win_from <= ny[i] < win_to) or (D["wd"] == 4 and ny[i] >= friday_cut):
                continue
            c = B["c"][i]; atr = D["atr"][i]
            for side in sides:
                if side in used:
                    continue
                stop = None
                if setup == "hold":
                    if ny[i] >= win_from:  # first window bar: enter at the next open
                        stop = c - side * 3 * atr if np.isfinite(atr) else None
                elif setup == "asia_bo":
                    lvl = R["asia_hi"] if side == 1 else R["asia_lo"]
                    prior = B["c"][i - 1] if i > 0 else c
                    if (c - lvl) * side > 0 and (prior - lvl) * side <= 0:
                        stop = R["asia_mid"]
                elif setup == "ib_bo":
                    if ny[i] < 9.5: continue
                    lvl = R["ib_hi"] if side == 1 else R["ib_lo"]
                    prior = B["c"][i - 1]
                    if (c - lvl) * side > 0 and (prior - lvl) * side <= 0:
                        stop = R["ib_mid"]
                elif setup == "pd_bo":
                    lvl = R["pd_vah"] if side == 1 else R["pd_val"]
                    prior = B["c"][i - 1] if i > 0 else c
                    if (c - lvl) * side > 0 and (prior - lvl) * side <= 0:
                        stop = R["pd_poc"]
                elif setup == "pd_reclaim":
                    if side == 1 and below and R["pd_val"] < c < R["pd_poc"] and np.isfinite(atr):
                        stop = lo_sofar - 0.5 * atr
                    if side == -1 and above and R["pd_poc"] < c < R["pd_vah"] and np.isfinite(atr):
                        stop = hi_sofar + 0.5 * atr
                if stop is None:
                    continue
                e = B["next5"][i]
                if e >= len(D["o5"]):
                    continue
                entry = D["o5"][e]
                risk = (entry - stop) * side
                if risk <= 0 or risk < min_stop_pct / 100 * entry or risk > max_stop_pct / 100 * entry:
                    continue
                target = entry + side * rr * risk if rr else None
                j = e; reason = None
                while True:
                    if D["ny5"][j] >= flat_at and j > e:
                        x, reason = D["o5"][j], "time"; break
                    if (D["l5"][j] <= stop) if side == 1 else (D["h5"][j] >= stop):
                        x, reason = stop, "stop"; break
                    if target is not None and ((D["h5"][j] >= target) if side == 1 else (D["l5"][j] <= target)):
                        x, reason = target, "target"; break
                    if j == len(D["o5"]) - 1:
                        x, reason = D["c5"][j], "end"; break
                    j += 1
                r = ((x - entry) * side - cost) / risk
                out.append((D["day"], setup, side, entry, stop, x, reason, r))
                used.add(side); n_tr += 1; busy = j
                break
            if setup == "hold" and n_tr:
                break
    return pd.DataFrame(out, columns=["day", "setup", "side", "entry", "stop", "exit", "reason", "r"])


def summary(T):
    if T.empty:
        return {"n": 0}
    r = T.r
    yrs = T.groupby(pd.to_datetime(T.day).dt.year).r.sum()
    w, l = r[r > 0].sum(), -r[r <= 0].sum()
    eq = r.cumsum(); dd = (eq - eq.cummax().clip(lower=0)).min()
    return {"n": len(T), "win%": round((r > 0).mean() * 100, 1), "expR": round(r.mean(), 3),
            "PF": round(w / l, 2) if l > 0 else None, "totR": round(r.sum(), 1), "maxDD_R": round(dd, 1),
            "pos_years": f"{int((yrs > 0).sum())}/{len(yrs)}"}
