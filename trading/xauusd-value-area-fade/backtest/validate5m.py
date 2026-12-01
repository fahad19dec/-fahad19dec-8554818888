import sys
import pandas as pd
sys.path.insert(0, sys.argv[1])
import backtest as bt
T = pd.read_csv(sys.argv[2]); m5 = bt.load(sys.argv[3])
T["entry_time"] = pd.to_datetime(T.entry_time)
T = T[T.entry_time >= m5.index.min()]
rows = []
for t in T.itertuples():
    g = m5[(m5.index >= t.entry_time) & (m5.session == pd.Timestamp(t.session).date())]
    risk = (t.entry - t.stop) * t.side
    exit_, why = None, None
    for c in g.itertuples():
        if c.sess_hour >= 15 + 6:
            exit_, why = c.open, "time"; break
        if (c.low <= t.stop) if t.side == 1 else (c.high >= t.stop):
            exit_, why = t.stop, "stop"; break
        if (c.high >= t.target) if t.side == 1 else (c.low <= t.target):
            exit_, why = t.target, "target"; break
    if exit_ is None:
        exit_, why = g.close.iloc[-1], "end"
    r5 = ((exit_ - t.entry) * t.side - 0.40) / risk
    rows.append((str(t.entry_time)[:16], t.setup, t.reason, round(t.r, 2), why, round(r5, 2)))
R = pd.DataFrame(rows, columns=["entry", "setup", "1h_exit", "1h_R", "5m_exit", "5m_R"])
print(R.to_string(index=False))
print("trades:", len(R), "| same exit type:", (R["1h_exit"] == R["5m_exit"]).sum(), "| sum R 1h:", R["1h_R"].sum().round(2), "5m:", R["5m_R"].sum().round(2))
