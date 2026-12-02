//+------------------------------------------------------------------+
//| ValueAreaFade_XAUUSD.mq5                                         |
//| Failed-auction fade back into the prior session's value area,    |
//| targeting the POC. XAUUSD, H1 signals, flat every day.           |
//|                                                                  |
//| Built from the order-flow concepts in the source video:          |
//|  - volume profile: prior session POC / VAH / VAL (70%)           |
//|  - balance vs imbalance: a move outside value that fails and     |
//|    closes back inside is a failed auction -> trade back to POC   |
//|  - delta (optional): the signal bar's estimated delta must agree |
//| Absorption and gamma filters were tested and did not help.       |
//|                                                                  |
//| WARNING: a 9-year XAUUSD backtest (2017-2025) shows this strategy |
//| LOSES money (PF 0.70). Do not trade it. See STRATEGY.md.          |
//| See STRATEGY.md for the rules, the backtest and its limits.      |
//| Not financial advice. Run it on a demo / in the Strategy Tester  |
//| before any real or funded account.                               |
//+------------------------------------------------------------------+
#property copyright "fahad19dec"
#property version   "1.00"

#include <Trade\Trade.mqh>

bool TryOpen(int dir, double entry, double stop, double target);

//--- risk
input double InpInitialBalance   = 25000;  // Account initial balance (prop rules are based on it)
input double InpRiskPercent      = 0.75;   // Risk per trade, % of initial balance
input double InpDailyStopPercent = 2.0;    // Stop trading for the day after this loss (% of initial)
input double InpMaxLossGuardPct  = 8.0;    // Stop trading if equity falls this far below initial (%)
input int    InpMaxTradesPerDay  = 2;      // Max new trades per day
//--- strategy
input bool   InpUseDeltaFilter   = false;  // Conservative mode: signal bar delta must agree
input double InpValueAreaPct     = 70.0;   // Value area, % of session volume
input double InpBinSize          = 1.0;    // Volume profile bin size (price units, $)
input int    InpAtrPeriod        = 14;     // H1 ATR period for the stop buffer
input double InpStopBufferAtr    = 0.5;    // Stop beyond the session extreme by this x ATR
input double InpMinRR            = 0.8;    // Skip if POC is closer than this x risk
input double InpMinStopPct       = 0.15;   // Skip if stop is under this % of price
input double InpMaxStopPct       = 1.2;    // Skip if stop is over this % of price
//--- time (New York hours)
input int    InpServerMinusNY    = 7;      // Server time minus New York time, hours (FundedNext: 7)
input int    InpEntryFromNY      = 3;      // First signal bar (NY hour, London open)
input int    InpEntryToNY        = 13;     // No signal bars from this NY hour
input int    InpFlatAtNY         = 15;     // Close everything at this NY hour
input int    InpFridayCutoffNY   = 11;     // No new trades on Friday from this NY hour
//--- news
input bool   InpNewsFilter       = true;   // Skip entries near high-impact USD news
input int    InpNewsMinutes      = 15;     // ...within this many minutes before/after
//--- misc
input long   InpMagic            = 260117; // Magic number
input int    InpSlippagePoints   = 50;     // Max slippage, points

CTrade   trade;
int      atrHandle = INVALID_HANDLE;
datetime lastBarTime = 0;
datetime profileDay = 0;
double   gPOC = 0, gVAH = 0, gVAL = 0;
bool     haltedForever = false;

//+------------------------------------------------------------------+
int OnInit()
{
   atrHandle = iATR(_Symbol, PERIOD_H1, InpAtrPeriod);
   if(atrHandle == INVALID_HANDLE)
   {
      Print("ATR handle failed");
      return INIT_FAILED;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpSlippagePoints);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(atrHandle != INVALID_HANDLE) IndicatorRelease(atrHandle);
}

//+------------------------------------------------------------------+
int NYHour(datetime serverTime)
{
   MqlDateTime t;
   datetime ny = serverTime - InpServerMinusNY * 3600;
   TimeToStruct(ny, t);
   return t.hour;
}

int NYWeekday(datetime serverTime)
{
   MqlDateTime t;
   datetime ny = serverTime - InpServerMinusNY * 3600;
   TimeToStruct(ny, t);
   return t.day_of_week; // 0 = Sunday ... 5 = Friday
}

//+------------------------------------------------------------------+
//| Volume profile of [from, to) from M5 bars (tick volume spread     |
//| evenly over each bar's range). Returns false if no data.          |
//+------------------------------------------------------------------+
bool BuildProfile(datetime from, datetime to, double &poc, double &vah, double &val)
{
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, PERIOD_M5, from, to - 1, r);
   if(n < 24) return false;

   double lo = DBL_MAX, hi = -DBL_MAX;
   for(int i = 0; i < n; i++)
   {
      lo = MathMin(lo, r[i].low);
      hi = MathMax(hi, r[i].high);
   }
   lo = MathFloor(lo / InpBinSize) * InpBinSize;
   hi = MathCeil(hi / InpBinSize) * InpBinSize;
   int bins = (int)MathRound((hi - lo) / InpBinSize) + 1;
   if(bins < 3 || bins > 20000) return false;

   double vol[];
   ArrayResize(vol, bins);
   ArrayInitialize(vol, 0.0);
   double total = 0;
   for(int i = 0; i < n; i++)
   {
      int a = (int)MathFloor((r[i].low - lo) / InpBinSize);
      int b = (int)MathFloor((r[i].high - lo) / InpBinSize);
      a = MathMax(0, MathMin(bins - 1, a));
      b = MathMax(0, MathMin(bins - 1, b));
      double v = (double)r[i].tick_volume / (double)(b - a + 1);
      for(int k = a; k <= b; k++) vol[k] += v;
      total += (double)r[i].tick_volume;
   }
   if(total <= 0) return false;

   int pocI = ArrayMaximum(vol);
   int loI = pocI, hiI = pocI;
   double acc = vol[pocI];
   double target = total * InpValueAreaPct / 100.0;
   while(acc < target && (loI > 0 || hiI < bins - 1))
   {
      double up = (hiI < bins - 1) ? vol[hiI + 1] : -1;
      double dn = (loI > 0) ? vol[loI - 1] : -1;
      if(up >= dn) { hiI++; acc += up; }
      else         { loI--; acc += dn; }
   }
   poc = lo + (pocI + 0.5) * InpBinSize;
   vah = lo + (hiI + 1) * InpBinSize;
   val = lo + loI * InpBinSize;
   return (val < poc && poc < vah);
}

//+------------------------------------------------------------------+
bool HasOpenPosition()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return true;
   }
   return false;
}

void CloseAll(const string why)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
      {
         if(trade.PositionClose(ticket))
            PrintFormat("Closed #%I64u (%s)", ticket, why);
      }
   }
}

// Trades opened today by this EA; dir = +1 long, -1 short, 0 any.
// Also returns today's closed P/L of this EA's deals.
int TradesToday(datetime dayStart, int dir, double &closedPL)
{
   closedPL = 0;
   int count = 0;
   if(!HistorySelect(dayStart, TimeCurrent() + 60)) return 0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(entry == DEAL_ENTRY_IN)
      {
         long type = HistoryDealGetInteger(d, DEAL_TYPE);
         int ddir = (type == DEAL_TYPE_BUY) ? 1 : -1;
         if(dir == 0 || dir == ddir) count++;
      }
      else
      {
         closedPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
      }
   }
   return count;
}

double FloatingPL()
{
   double pl = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         pl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return pl;
}

// High-impact USD event within +-InpNewsMinutes of t (server time)?
// The economic calendar is not available in the Strategy Tester, where this returns false.
bool NewsNear(datetime t)
{
   if(!InpNewsFilter) return false;
   if(MQLInfoInteger(MQL_TESTER)) return false;
   MqlCalendarValue values[];
   datetime from = t - InpNewsMinutes * 60, to = t + InpNewsMinutes * 60;
   int n = CalendarValueHistory(values, from, to, NULL, "USD");
   for(int i = 0; i < n; i++)
   {
      MqlCalendarEvent ev;
      if(CalendarEventById(values[i].event_id, ev) && ev.importance == CALENDAR_IMPORTANCE_HIGH)
         return true;
   }
   return false;
}

double LotsForRisk(double riskPrice)
{
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE_LOSS);
   if(tickValue <= 0) tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(tickValue <= 0 || tickSize <= 0 || step <= 0 || riskPrice <= 0) return 0;
   double moneyPerLot = riskPrice / tickSize * tickValue;
   double riskMoney = InpInitialBalance * InpRiskPercent / 100.0;
   double lots = MathFloor(riskMoney / moneyPerLot / step) * step;   // always round down
   if(lots < minLot) return 0;                                       // never round risk up
   return MathMin(lots, maxLot);
}

//+------------------------------------------------------------------+
void OnTick()
{
   if(haltedForever) return;
   datetime now = TimeCurrent();
   datetime dayStart = iTime(_Symbol, PERIOD_D1, 0);
   datetime prevDayStart = iTime(_Symbol, PERIOD_D1, 1);
   if(dayStart == 0 || prevDayStart == 0) return;

   //--- prop-firm guards (checked every tick)
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(equity <= InpInitialBalance * (1.0 - InpMaxLossGuardPct / 100.0))
   {
      CloseAll("max-loss guard");
      haltedForever = true;
      Print("Max-loss guard hit: EA stopped. Review before restarting.");
      return;
   }
   double closedToday;
   int nToday = TradesToday(dayStart, 0, closedToday);
   double dayPL = closedToday + FloatingPL();
   bool dayStopped = dayPL <= -InpInitialBalance * InpDailyStopPercent / 100.0;
   if(dayStopped && HasOpenPosition()) CloseAll("daily stop");

   //--- flat by InpFlatAtNY, no overnight holds
   if(NYHour(now) >= InpFlatAtNY && NYHour(now) < 18 && HasOpenPosition()) CloseAll("end of day");

   //--- everything else runs once per new H1 bar
   datetime barTime = iTime(_Symbol, PERIOD_H1, 0);
   if(barTime == lastBarTime) return;
   lastBarTime = barTime;

   //--- prior session's value area (once per day)
   if(profileDay != dayStart)
   {
      double poc, vah, val;
      if(!BuildProfile(prevDayStart, dayStart, poc, vah, val))
      {
         Print("No profile for the prior session yet");
         return;
      }
      gPOC = poc; gVAH = vah; gVAL = val;
      profileDay = dayStart;
      PrintFormat("Prior session value area: VAL %.2f  POC %.2f  VAH %.2f", gVAL, gPOC, gVAH);
   }

   if(dayStopped || nToday >= InpMaxTradesPerDay || HasOpenPosition()) return;

   //--- the signal bar is the H1 bar that just closed
   MqlRates b[];
   ArraySetAsSeries(b, true);
   if(CopyRates(_Symbol, PERIOD_H1, 1, 1, b) != 1) return;
   datetime sigTime = b[0].time;
   if(sigTime < dayStart) return;
   int h = NYHour(sigTime);
   if(h < InpEntryFromNY || h >= InpEntryToNY) return;
   if(NYWeekday(sigTime) == 5 && h >= InpFridayCutoffNY) return;

   //--- session extremes so far (today's H1 bars up to the signal bar)
   MqlRates s[];
   ArraySetAsSeries(s, false);
   int ns = CopyRates(_Symbol, PERIOD_H1, dayStart, sigTime, s);
   if(ns < 1) return;
   double sessLow = DBL_MAX, sessHigh = -DBL_MAX;
   for(int i = 0; i < ns; i++) { sessLow = MathMin(sessLow, s[i].low); sessHigh = MathMax(sessHigh, s[i].high); }

   double atr[];
   if(CopyBuffer(atrHandle, 0, 1, 1, atr) != 1) return;
   double range = b[0].high - b[0].low;
   double delta = (range > 0) ? (double)b[0].tick_volume * (2 * b[0].close - b[0].high - b[0].low) / range : 0;

   if(NewsNear(now)) { Print("High-impact USD news nearby: no entry"); return; }

   double dummy;
   //--- long: failed auction below value, closed back inside, below POC
   if(sessLow < gVAL && b[0].close > gVAL && b[0].close < gPOC && TradesToday(dayStart, 1, dummy) == 0
      && (!InpUseDeltaFilter || delta > 0))
   {
      double entry = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double stop = sessLow - InpStopBufferAtr * atr[0];
      if(TryOpen(1, entry, stop, gPOC)) return;
   }
   //--- short: failed auction above value, closed back inside, above POC
   if(sessHigh > gVAH && b[0].close < gVAH && b[0].close > gPOC && TradesToday(dayStart, -1, dummy) == 0
      && (!InpUseDeltaFilter || delta < 0))
   {
      double entry = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double stop = sessHigh + InpStopBufferAtr * atr[0];
      TryOpen(-1, entry, stop, gPOC);
   }
}

bool TryOpen(int dir, double entry, double stop, double target)
{
   double risk = (entry - stop) * dir;
   double reward = (target - entry) * dir;
   if(risk <= 0 || risk < entry * InpMinStopPct / 100.0 || risk > entry * InpMaxStopPct / 100.0)
   {
      PrintFormat("Skip %s: stop distance %.2f out of range", dir > 0 ? "long" : "short", risk);
      return false;
   }
   if(reward < InpMinRR * risk)
   {
      PrintFormat("Skip %s: POC only %.2fR away", dir > 0 ? "long" : "short", reward / risk);
      return false;
   }
   double lots = LotsForRisk(risk);
   if(lots <= 0)
   {
      Print("Skip: risk too small for the minimum lot");
      return false;
   }
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   stop = NormalizeDouble(stop, digits);
   target = NormalizeDouble(target, digits);
   bool ok = (dir > 0) ? trade.Buy(lots, _Symbol, 0, stop, target, "VA fade long")
                       : trade.Sell(lots, _Symbol, 0, stop, target, "VA fade short");
   PrintFormat("%s %.2f lots  entry~%.2f  SL %.2f  TP %.2f  (%.2fR)  result %d",
               dir > 0 ? "BUY" : "SELL", lots, entry, stop, target, reward / risk, trade.ResultRetcode());
   return ok;
}
//+------------------------------------------------------------------+
