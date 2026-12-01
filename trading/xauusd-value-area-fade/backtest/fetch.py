"""Download GC=F (COMEX gold futures) bars from Yahoo's chart API to CSV."""
import csv, json, sys, time, urllib.request

def fetch(symbol, interval, rng, out):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval={interval}&range={rng}&includePrePost=true"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)["chart"]["result"][0]
    t = d["timestamp"]; q = d["indicators"]["quote"][0]
    rows = 0
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["time", "open", "high", "low", "close", "volume"])
        for i, ts in enumerate(t):
            o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
            if None in (o, h, l, c):
                continue
            w.writerow([ts, o, h, l, c, v or 0]); rows += 1
    print(out, rows, "rows")

if __name__ == "__main__":
    d = sys.argv[1]
    fetch("GC=F", "60m", "730d", f"{d}/gc_1h.csv"); time.sleep(2)
    fetch("GC=F", "5m", "60d", f"{d}/gc_5m.csv"); time.sleep(2)
    fetch("GC=F", "1d", "10y", f"{d}/gc_1d.csv")
