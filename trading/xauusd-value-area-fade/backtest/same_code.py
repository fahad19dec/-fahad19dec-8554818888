import sys, json
from dataclasses import replace, asdict
sys.path.insert(0, sys.argv[1])
import backtest as bt, pandas as pd
df, S = bt.prepare(bt.load(sys.argv[2]))
FINAL = replace(bt.Params(), trend=False, regime=False, absorption=False, delta_confirm=False, stop_buf_atr=0.5)
for name, p in [("final", FINAL), ("conservative (delta)", replace(FINAL, delta_confirm=True))]:
    tr = bt.run(df, p)
    T = pd.DataFrame([asdict(t) for t in tr]); T["y"] = T.session.str[:4]
    s = bt.stats(tr, 1.0)
    print("==", name, {k: s[k] for k in ("trades", "win_rate_pct", "expectancy_R", "profit_factor", "total_return_pct", "max_drawdown_pct")})
    print(T.groupby("y").r.agg(n="count", win=lambda x: round((x > 0).mean() * 100, 1), expR="mean").round(3).T.to_string())
