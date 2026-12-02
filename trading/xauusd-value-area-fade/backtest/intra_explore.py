import sys, time
from dataclasses import replace
sys.path.insert(0, sys.argv[1])
import intraday as it
import pandas as pd
t0 = time.time()
df = it.prepare(it.load(sys.argv[2], "2017-01-01", "2022-01-01"))
print("train bars", len(df), "days", df.day.nunique(), f"{time.time()-t0:.0f}s")
setups = ("pd_fade", "pd_breakout", "asia_fade", "asia_breakout", "ib_fade", "ib_breakout")
for s in setups:
    t0 = time.time()
    tr = it.run(df, replace(it.P(), setups=(s,)))
    print(f"{s:14s}", it.stats(tr), f"{time.time()-t0:.0f}s", flush=True)
