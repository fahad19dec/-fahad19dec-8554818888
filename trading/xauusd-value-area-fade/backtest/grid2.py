import sys, time, pickle, itertools
import pandas as pd
sys.path.insert(0, sys.argv[1])
import intraday2 as it2
t0 = time.time()
cache = sys.argv[3]
try:
    days = pickle.load(open(cache, "rb"))
except FileNotFoundError:
    days = it2.build(sys.argv[2]); pickle.dump(days, open(cache, "wb"))
print("days", len(days), f"{time.time()-t0:.0f}s", flush=True)
yr = lambda D: D["day"].year
train = [D for D in days if 2017 <= yr(D) <= 2020]
val = [D for D in days if 2021 <= yr(D) <= 2022]
rows = []
for setup, tn, rr in itertools.product(["asia_bo", "ib_bo", "pd_bo", "pd_reclaim"], [0, 20, 50, 100], [1.5, 2.0, 3.0, None]):
    a = it2.summary(it2.run(train, setup, tn, rr)); b = it2.summary(it2.run(val, setup, tn, rr))
    rows.append({"setup": setup, "trend": tn, "rr": rr or "15:00",
                 **{f"tr_{k}": v for k, v in a.items()}, **{f"va_{k}": v for k, v in b.items()}})
for tn in (20, 50, 100):
    a = it2.summary(it2.run(train, "hold", tn, None)); b = it2.summary(it2.run(val, "hold", tn, None))
    rows.append({"setup": "hold (benchmark)", "trend": tn, "rr": "15:00", **{f"tr_{k}": v for k, v in a.items()}, **{f"va_{k}": v for k, v in b.items()}})
R = pd.DataFrame(rows); R.to_csv(sys.argv[4], index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
print(R[["setup", "trend", "rr", "tr_n", "tr_win%", "tr_expR", "tr_PF", "tr_pos_years", "va_n", "va_win%", "va_expR", "va_PF", "va_pos_years"]].to_string(index=False))
print(f"total {time.time()-t0:.0f}s")
