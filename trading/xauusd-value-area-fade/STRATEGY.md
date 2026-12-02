# XAUUSD Value-Area Fade

A day-trading strategy for gold, built from the five order-flow concepts in
"5 Orderflow Concepts That Changed The Way I Trade" (volume profile,
absorption, delta, balance/imbalance, gamma levels), then tested on 27 months
of gold data. Only the parts that held up in testing are kept.

> **⚠️ Update, 2 December 2026: do not trade this strategy.**
>
> The results further down came from gold *futures* data (2024–2026). Running
> the exact same code on 9 years of *spot XAUUSD* 5-minute data with tick
> volume (2017–2025, the same kind of data as an MT5 account) shows it
> **loses money**:
>
> | | Trades | Win rate | Avg per trade | Profit factor |
> |---|---|---|---|---|
> | Main version | 560 | 41.6% | −0.16R | 0.70 |
> | Conservative (delta) | 345 | 40.6% | −0.18R | 0.66 |
>
> The main version ended only 2 of 9 years in profit: 2025 (+0.17R per trade) and 2018, which was close to breakeven (+0.9R for the whole year).
> The 2024–2026 result was a feature of that period and data source, not a
> lasting edge.
>
> An intraday rebuild on 15-minute signals also failed on 2017–2021. It
> tested fades and breakouts at the prior day's value area, the Asian-session
> value area and the New York initial balance. All six setups lost money after
> costs (profit factor 0.64–0.80), so none went on to the 2022–2025 test.
> Gold's intraday momentum and time-of-day drift were also checked and are too
> small or too unstable to trade after costs.
>
> See "9-year XAUUSD check" at the end of this file.

**Not financial advice.** This is a backtest of past data with the
assumptions listed below. It does not predict future results. Run it on a demo
account or in the MT5 Strategy Tester before any real or funded account.

## What the video teaches, and what survived testing

| Concept from the video | How it was tested on gold | Kept? |
|---|---|---|
| 1. Volume profile: high-volume nodes are the real support | Prior session's POC (busiest price) and 70% value area (VAH/VAL), built from volume | **Yes**: the core of the strategy |
| 4. Balance vs imbalance (Auction Market Theory) | *Failed auction*: price leaves the value area, fails, and closes back inside, so trade back to the POC. *Acceptance*: two closes outside the value area, so trade the breakout | **Fade kept**: positive in both test periods. **Breakout dropped**: lost money in both |
| 3. Delta: price up while delta is negative = fake move | Gold CFDs have no real bid/ask delta, so it's estimated per bar as volume × where the bar closed in its range | **Optional**: raises the win rate and lowers drawdown, but halves the number of trades |
| 2. Absorption: heavy volume that can't push price | High relative volume plus a long rejection wick at the value-area edge | **Dropped**: on hourly bars it removed almost every trade without improving results |
| 5. Gamma: positive = choppy day, negative = trend day | No history of gold options gamma is available; tested a volatility-regime stand-in (10-day vs 60-day ATR) | **Dropped**: made out-of-sample results worse |

True footprint, absorption and delta need exchange order-flow data, which spot
gold and MT5 tick volume don't provide. On gold, the volume-profile and
auction logic is what carried over.

## The rules

Every trading day (server day, 17:00 to 17:00 New York, the same as
FundedNext's daily-loss reset):

1. **Build yesterday's volume profile.** Find the POC and the 70% value area
   (VAL to VAH).
2. **Wait for a failed auction** during London and New York hours. The signal
   is an hourly bar that opens between 03:00 and 13:00 New York time.
   - **Long:** today's price has traded below VAL, and an hourly bar closes
     back above VAL but below the POC.
   - **Short:** today's price has traded above VAH, and an hourly bar closes
     back below VAH but above the POC.
   - **Conservative mode only:** the signal bar's estimated delta must agree
     (positive for longs, negative for shorts).
3. **Enter** at the next bar's open.
   - **Stop-loss:** beyond today's extreme by 0.5 × hourly ATR(14).
   - **Take-profit:** yesterday's POC.
   - **Skip the trade** if the POC is less than 0.8R away, or the stop is under
     0.15% or over 1.2% of price.
4. **Manage:** at most one long and one short per day, one position at a time.
   No new trades on Friday after 11:00 New York.
5. **Exit** at the stop, the target, or **15:00 New York**. Never hold
   overnight or over a weekend.
6. **Size** each trade to a fixed % of the initial balance. Lots are rounded
   down, never up.

## Results

Data: COMEX gold futures (GC=F) hourly bars with exchange volume, from Yahoo
Finance. That's the same $/oz price as XAUUSD.

- **Test period:** 7 October 2024 to 1 December 2026.
- **Costs:** $0.40/oz per round trip is charged on every trade, covering
  spread, commission and slippage.
- **Training and test split:** settings were chosen on data up to 30 November
  2025 only. The last 12 months were then run once as an unseen test.

### Main version (no delta filter)

| | Training (Oct 2024–Nov 2025) | Unseen test (Dec 2025–Dec 2026) | Whole period |
|---|---|---|---|
| Trades | 63 | 47 | 110 |
| Trades per month | 4.5 | 3.6 | 4.1 |
| Win rate | 58.7% | 57.4% | **58.2%** |
| Average win / loss | +1.03R / −0.97R | +1.10R / −1.03R | +1.06R / −0.99R |
| Expectancy per trade | +0.21R | +0.19R | **+0.20R** |
| Profit factor | 1.52 | 1.44 | **1.48** |
| Longest losing streak | 5 | 3 | 5 |

The whole period at different risk levels:

| Risk per trade | Total return | Avg per month | Max drawdown | Worst day | Worst month | Positive months |
|---|---|---|---|---|---|---|
| 0.5% | +11.1% | +0.41% | −4.1% | −0.54% | −1.6% | 18/27 |
| 0.75% | +16.6% | +0.61% | −6.2% | −0.81% | −2.4% | 18/27 |
| 1.0% | +22.1% | +0.82% | −8.2% | −1.08% | −3.1% | 18/27 |

### Conservative version (delta filter on)

| | Training | Unseen test | Whole period |
|---|---|---|---|
| Trades | 38 | 22 | 60 (2.2 per month) |
| Win rate | 63.2% | 59.1% | **61.7%** |
| Expectancy | +0.22R | +0.24R | +0.23R |
| Profit factor | 1.64 | 1.56 | **1.61** |
| Max drawdown at 1% risk | | | **−4.4%** |
| Total return at 1% risk | | | +13.5% |

### Checks

- **Robustness:** of 96 setting combinations tested on the fade, 76% made
  money in the unseen year. The edge doesn't depend on one lucky setting.
- **Fill check:** all 8 trades in the last 60 days were replayed on 5-minute
  bars. Every exit matched the hourly-bar backtest (stop, target or time).
- **Direction:** shorts carry the edge (63.8% win rate, +0.38R per trade).
  Longs are about breakeven (51.9%, 0.0R). Both are kept, because removing the
  longs after seeing this would be fitting to the past.
- **Current form:** the last 2 months were weak, with 2 wins and 6 losses
  (−3.9R) since late September 2026. That's within the historical drawdown,
  but it is a losing stretch right now.

### Monthly results (main version, in R)

| Month | Trades | Wins | R |
|---|---|---|---|
| 2024-10 | 5 | 3 | +0.36 |
| 2024-11 | 3 | 2 | +0.99 |
| 2024-12 | 7 | 5 | +5.21 |
| 2025-01 | 4 | 2 | +0.58 |
| 2025-02 | 4 | 2 | +0.78 |
| 2025-03 | 6 | 4 | +2.45 |
| 2025-04 | 6 | 5 | +4.26 |
| 2025-05 | 2 | 2 | +1.10 |
| 2025-06 | 6 | 3 | −0.27 |
| 2025-07 | 8 | 5 | +1.33 |
| 2025-08 | 3 | 1 | −1.28 |
| 2025-09 | 5 | 1 | −2.86 |
| 2025-10 | 2 | 0 | −2.03 |
| 2025-11 | 2 | 2 | +2.42 |
| 2025-12 | 4 | 2 | +0.63 |
| 2026-01 | 3 | 3 | +2.93 |
| 2026-02 | 2 | 2 | +2.05 |
| 2026-03 | 2 | 2 | +2.70 |
| 2026-04 | 6 | 2 | −3.14 |
| 2026-05 | 5 | 4 | +2.04 |
| 2026-06 | 3 | 2 | +0.89 |
| 2026-07 | 5 | 2 | −0.76 |
| 2026-08 | 3 | 1 | −1.23 |
| 2026-09 | 7 | 5 | +5.80 |
| 2026-10 | 3 | 1 | −1.08 |
| 2026-11 | 3 | 0 | −3.07 |
| 2026-12 (1 day) | 1 | 1 | +1.32 |

## Fit for funded accounts

- **Daily loss limit: safe by design.** One trade risks at most 1% and there
  are at most 2 trades a day. The worst day in the test was −1.08% at 1% risk,
  far inside a 5% daily limit. The EA also stops for the day at −2%.
- **Max loss: depends on risk.** At 1% risk the worst drawdown (−8.2%) came
  close to a 10% limit. **0.5–0.75% is the safer range.**
- **14-day FundedNext free trial: it won't pass.** About 4 trades a month
  can't make +5% in 14 days. In 553 simulated 14-day windows, none reached the
  target, and none failed either.
- **Challenges with no time limit: a good fit.** I reshuffled the backtest's
  trades 20,000 times to estimate the chance of reaching the target before a
  −10% loss:

  | Target | Risk 0.5% | Risk 0.75% | Risk 1% |
  |---|---|---|---|
  | +5% | 99.9% (~41 trades, ~10 months) | 99.1% (~25 trades, ~6 months) | 97.5% (~18 trades, ~4.5 months) |
  | +8% | 99.8% (~70 trades) | 99.0% (~44 trades) | 97.0% (~31 trades) |

  These numbers assume the past edge continues and trades are independent.
  They are not a guarantee.
- **Bots are allowed.** FundedNext allows EAs on accounts below $50,000. On
  $50,000 and above it must be traded by hand.
- **News:** FundedNext has no news restriction in challenge phases. On a
  funded account, profit from trades opened or closed within 5 minutes of
  high-impact news counts at 40%. The EA skips entries within 15 minutes of
  high-impact USD news.

## Limitations

- **Futures, not CFD data.** It was tested on COMEX gold futures with exchange
  volume. Your MT5 XAUUSD feed has broker tick volume instead, so the value
  areas will differ slightly. Spot and futures also differ by a small premium.
- **A short history.** 2.4 years of hourly data, during a strong gold bull run
  ($2,340 to $3,630). A different market regime could behave differently.
- **Costs.** $0.40/oz is an estimate. Check your account's spread and
  commission on gold; the edge per trade is only about $3/oz.
- **Order-flow concepts are approximations.** Delta is estimated from bars,
  and absorption and gamma couldn't be tested with real data.
- **The EA has not been compiled or tested.** I wrote it without access to
  MetaTrader. Compile it in MetaEditor and run the Strategy Tester (Every tick
  based on real ticks) before using it. The news filter does nothing inside the
  Strategy Tester.

## Files

| File | What it is |
|---|---|
| `ValueAreaFade_XAUUSD.mq5` | MT5 Expert Advisor (main version; set `InpUseDeltaFilter = true` for conservative) |
| `backtest/fetch.py` | Downloads the gold data from Yahoo |
| `backtest/backtest.py` | Volume profile, strategy, stats and the prop-firm simulation |
| `backtest/final.py` | Produces `results/results.json` and the trade lists |
| `backtest/grid.py` | The 96-combination robustness test |
| `backtest/validate5m.py` | Replays recent trades on 5-minute bars |
| `results/` | All stats, every trade and the grid results |

Run the backtest yourself (Python 3 with numpy and pandas):

```bash
mkdir -p data && python3 backtest/fetch.py data
```

```bash
python3 backtest/final.py backtest data/gc_1h.csv results
```

Yahoo only serves the last 730 days of hourly data, so a later run covers a
later window and its numbers will differ slightly.

## 9-year XAUUSD check (added 2 December 2026)

Data: XAUUSD 5-minute bars with tick volume, January 2017 to 1 December 2025,
from the `emjeh/xauusddatam5` dataset on Hugging Face. It's in MT5 server time
(GMT+2/+3), the same as FundedNext. Costs were $0.40/oz per round trip.

### The hourly strategy above, same code, by year

| Year | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|
| Trades | 58 | 64 | 64 | 57 | 61 | 63 | 73 | 76 | 41 |
| Win rate | 32.8% | 50.0% | 48.4% | 35.1% | 47.5% | 38.1% | 37.0% | 38.2% | 51.2% |
| Avg R | −0.33 | +0.01 | −0.01 | −0.33 | −0.04 | −0.26 | −0.25 | −0.25 | +0.17 |

### Intraday rebuild (15-minute signals), training years 2017–2021

| Setup | Trades | Per month | Win rate | Avg R | Profit factor |
|---|---|---|---|---|---|
| Prior-day value area: fade | 497 | 8.3 | 39.6% | −0.24 | 0.64 |
| Prior-day value area: breakout | 782 | 13.0 | 42.3% | −0.12 | 0.80 |
| Asian value area: fade | 349 | 5.8 | 48.4% | −0.18 | 0.70 |
| Asian value area: breakout | 1,403 | 23.4 | 40.0% | −0.16 | 0.74 |
| NY initial balance: fade | 320 | 5.3 | 47.2% | −0.14 | 0.75 |
| NY initial balance: breakout | 753 | 12.6 | 42.9% | −0.10 | 0.77 |

The prior-day fade is still negative with zero costs (−0.04R per trade over
2017–2025). That means it isn't just costs: there's no edge.

### Other intraday effects

- **Intraday momentum** (does the move to 10:00 New York predict the move from
  10:00 to 15:00?): the correlation flips sign by year. The two moves go the
  same way only 45–57% of the time.
- **Time-of-day drift:** the average move in most hours is a few cents, under
  the $0.40 cost of a trade, and its direction changes between 2017–2021 and
  2022–2025.

Code for these checks: `backtest/intraday.py`, `backtest/same_code.py`,
`backtest/to_hourly.py`, `backtest/intra_explore.py`, `backtest/intra_diag.py`.

## Attempt to make it profitable (added 2 December 2026)

Goal: adjust the intraday system until it makes money, without curve-fitting.
The 9 years were split into three blocks:

- **2017–2020:** choose settings here.
- **2021–2022:** confirm them here.
- **2023–2025:** a final test, run only if something passed both.

The main adjustment was a **trend filter**, the bigger auction in Auction
Market Theory terms: trade longs only when gold is above its 20-, 50- or
100-day average, and shorts only below. It was applied to four setups:

1. Asian-range breakout
2. NY initial-balance breakout
3. Breakout above or below the prior day's value area
4. Reclaim of the prior day's value area

Each ran with four profit targets (1.5R, 2R, 3R, or hold to 15:00 New York),
for 64 combinations plus a benchmark: simply holding in the trend direction
from 03:00 to 15:00 New York.

**Result: nothing passed.**

- **No setting made money in 2017–2020.** All 64 combinations had a negative
  average result per trade, and so did the benchmark. The final test was
  never run.
- **Initial-balance breakouts were the only near-miss.** With a trend filter
  they were profitable in 2021–2022 (profit factor 1.14–1.49), but they lost
  in every one of the four 2017–2020 years. Choosing them on the strength of
  those two years would be curve-fitting.
- **There's no edge before costs either.** With zero trading costs the setups
  average between −0.01R and +0.05R per trade. At $0.20/oz, half the assumed
  cost, every one loses money.

Full results: `results/grid2_results.csv`. Code: `backtest/intraday2.py`,
`backtest/grid2.py`.
