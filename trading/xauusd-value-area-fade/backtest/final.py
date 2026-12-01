import sys, json, datetime as dt
from dataclasses import replace, asdict
import numpy as np, pandas as pd
sys.path.insert(0, sys.argv[1])
import backtest as bt
out = sys.argv[3]
df, S = bt.prepare(bt.load(sys.argv[2]))
split = dt.date(2025, 12, 1)
FINAL = replace(bt.Params(), trend=False, regime=False, absorption=False, delta_confirm=False, stop_buf_atr=0.5)
CONSERVATIVE = replace(FINAL, delta_confirm=True)
res = {"params_final": asdict(FINAL)}
rng = np.random.default_rng(7)

def mc(rs, risk, target, mll, dll=5.0, per_day=2, n=20000, max_trades=400):
    """Bootstrap trade order: chance of reaching +target before -mll, and trades needed."""
    rs = np.asarray(rs); hit = []; fail = 0
    for _ in range(n):
        eq = 0.0
        for k in range(1, max_trades + 1):
            eq += rng.choice(rs) * risk
            if eq <= -mll: fail += 1; break
            if eq >= target: hit.append(k); break
    return {"pass_pct": round(100 * len(hit) / n, 1), "fail_pct": round(100 * fail / n, 1),
            "median_trades_to_target": int(np.median(hit)) if hit else None}

for name, p in [("final", FINAL), ("conservative_delta", CONSERVATIVE)]:
    trades = bt.run(df, p)
    T = pd.DataFrame([asdict(t) for t in trades])
    IS_t = [t for t in trades if pd.Timestamp(t.session).date() < split]
    OOS_t = [t for t in trades if pd.Timestamp(t.session).date() >= split]
    r = {"in_sample": bt.stats(IS_t), "out_of_sample": bt.stats(OOS_t)}
    for risk in (0.5, 0.75, 1.0):
        r[f"full_period_risk_{risk}"] = bt.stats(trades, risk)
    sessions = sorted(df.session.unique())
    sessions = [s for s in sessions if s >= T.session.min()[:10] and True] if False else [s for s in sessions if str(s) >= T.session.min()]
    for risk in (0.5, 1.0):
        r[f"free_trial_14d_risk_{risk}"] = bt.funded_sim(trades, sessions, risk)
    rs = T.r.values
    r["no_time_limit_mc"] = {f"target{tg}_risk{rk}": mc(rs, rk, tg, 10.0) for tg in (5.0, 8.0) for rk in (0.5, 0.75, 1.0)}
    res[name] = r
    T.to_csv(f"{out}/trades_{name}.csv", index=False)
json.dump(res, open(f"{out}/results.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "params_final"}, indent=1, default=str)[:7000])
