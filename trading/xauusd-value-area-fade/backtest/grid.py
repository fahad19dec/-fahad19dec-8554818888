import sys, itertools, datetime as dt, json
from dataclasses import replace
sys.path.insert(0, sys.argv[1])
import backtest as bt, pandas as pd
df, S = bt.prepare(bt.load(sys.argv[2]))
split = dt.date(2025, 12, 1)
IS = df[df.session < split]; OOS = df[df.session >= split]
base = replace(bt.Params(), trend=False)
rows = []
grid = dict(absorption=[False, True], delta_confirm=[False, True], regime=[False, True],
            fade_target=["poc", "far"], be_at_r=[0.0, 0.5], stop_buf_atr=[0.1, 0.25, 0.5])
for combo in itertools.product(*grid.values()):
    kw = dict(zip(grid.keys(), combo))
    p = replace(base, relvol_min=1.0, wick_min=0.3, **kw)
    a = bt.stats(bt.run(IS, p)); b = bt.stats(bt.run(OOS, p))
    if a["trades"] == 0 or b["trades"] == 0: continue
    rows.append({**kw, "IS_n": a["trades"], "IS_win": a["win_rate_pct"], "IS_exp": a["expectancy_R"], "IS_pf": a["profit_factor"], "IS_dd": a["max_drawdown_pct"],
                 "OOS_n": b["trades"], "OOS_win": b["win_rate_pct"], "OOS_exp": b["expectancy_R"], "OOS_pf": b["profit_factor"], "OOS_dd": b["max_drawdown_pct"]})
R = pd.DataFrame(rows)
R.to_csv(sys.argv[3], index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print("combos:", len(R), "| share with OOS expectancy > 0:", round((R.OOS_exp > 0).mean() * 100, 1), "%")
print("median OOS expR:", round(R.OOS_exp.median(), 3))
print(R[R.IS_n >= 30].sort_values("IS_exp", ascending=False).head(12).to_string(index=False))
