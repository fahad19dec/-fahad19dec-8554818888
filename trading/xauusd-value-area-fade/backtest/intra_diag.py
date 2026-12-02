import sys
from dataclasses import replace, asdict
sys.path.insert(0, sys.argv[1])
import intraday as it, pandas as pd
full = it.prepare(it.load(sys.argv[2], "2017-01-01"))
yrs = full.t.dt.year
def show(name, p):
    tr = it.run(full, p)
    T = pd.DataFrame([asdict(t) for t in tr]); T["y"] = T.day.str[:4]; T["stop$"] = (T.entry - T.stop).abs()
    g = T.groupby("y").agg(n=("r", "size"), win=("r", lambda x: round((x > 0).mean() * 100, 1)), expR=("r", "mean"), stop=("stop$", "median")).round(3)
    print("==", name, it.stats(tr)); print(g.T.to_string())
base = it.P(setups=("pd_fade",))
show("pd_fade 15m, cost 0", replace(base, cost=0.0))
show("pd_fade 60m (the hourly version), cost 0.40", replace(base, tf=60))
