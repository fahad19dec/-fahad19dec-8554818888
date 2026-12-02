"""5m XAUUSD (server time NY+7) -> hourly bars in backtest.py's format (UTC epoch)."""
import sys
from zoneinfo import ZoneInfo
import pandas as pd
df = pd.read_csv(sys.argv[1], sep=";")
df["t"] = pd.to_datetime(df.Date, format="%Y.%m.%d %H:%M")
df = df[df.t >= "2016-09-01"].set_index("t")
h = df.resample("60min", label="left", closed="left").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
ny = (h.index - pd.Timedelta(hours=7)).tz_localize(ZoneInfo("America/New_York"), ambiguous="NaT", nonexistent="NaT")
h = h[~ny.isna()]; ny = ny[~ny.isna()]
out = pd.DataFrame({"time": ((ny.tz_convert("UTC") - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1s")).values, "open": h.Open.values, "high": h.High.values,
                    "low": h.Low.values, "close": h.Close.values, "volume": h.Volume.values})
out.to_csv(sys.argv[2], index=False); print(len(out), "hourly bars")
