---
name: fundednext-mt5
description: Risk-gated MetaTrader 5 trading for a FundedNext account, through the `metatrader` MCP server (ariadng/metatrader-mcp-server). Shows prices, candles, the account, positions and history, and places, modifies and closes orders, but only after a stop-loss, position-size and daily-loss check passes and the user types yes for that exact ticket. Uses the FundedNext connector, when present, for the live daily-loss allowance and lot sizing. Use when the user wants to trade on MT5 or FundedNext: "buy", "sell", "place an order", "go long EURUSD", "set my stop", "move my SL", "close my position", "flatten", "my positions", "account dashboard", "how much can I still lose today", "show XAUUSD H1 candles".
user-invocable: true
---

# FundedNext MT5 Trading (risk-gated)

Based on the `trading` skill bundled with
[ariadng/metatrader-mcp-server](https://github.com/ariadng/metatrader-mcp-server)
(MIT, Copyright (c) 2025 Aria Dhanang). The tool reference is kept. What
changed: the original placed trades immediately with no confirmation. This
version needs a stop on every trade, sizes each trade to a dollar risk, checks
the account's FundedNext limits first, and waits for the user's yes.

This is a real trading account. A wrong parameter can breach the account.
Be exact, and when unsure, stop and ask.

---

## The account

Edit this block when you change accounts.

| | |
|---|---|
| MT5 login | 35526875 |
| Server | FundedNext-Server3 |
| Product | FundedNext Free Trial, 25K |
| FundedNext account_id | 4062109 (for the connector's free-trial tools) |
| Initial balance | $25,000 |
| FundedNext daily loss limit | $1,250 (5% of initial balance) |
| FundedNext max loss | $2,500 (10%), so equity must stay above $22,500 |
| Profit target | $1,250 (5%) |
| Trial ends | December 10, 2026 |

**Personal limits** (stricter than FundedNext's, the user can change them):

| | |
|---|---|
| Max risk per trade | $250 (1% of initial balance) |
| Personal daily stop | $625 lost today: no new entries until the next server day |
| Max new trades per day | 3 |
| Max open positions | 2 |

These exist because the previous 10 free trials on this login were all
breached by the daily loss limit. Do not loosen them unless the user
explicitly asks, and then repeat the new numbers back to them.

---

## FundedNext rules this skill enforces

- **Bots only below $50K.** FundedNext allows EAs, bots and automated tools
  on MT4/MT5 accounts **below $50,000**. On $50,000 and above, trading must be
  manual, including tools that only set SL, TP or lot size. If the account's
  initial balance is $50,000 or more, refuse to place, modify or close orders
  with these tools and say why. Reading data is still fine.
  (help.fundednext.com/en/articles/8020763)
- **Daily loss counts open trades.** FundedNext's current daily loss = closed
  results for the day + floating results of open positions, swaps and
  commissions included. (help.fundednext.com/en/articles/8019811)
- **The day resets at midnight server time:** 00:00 GMT+2, or GMT+3 while
  daylight saving is active. (help.fundednext.com/en/articles/8394309)
- **Only the account holder trades it.** Never help copy trades to or from
  another person's account, or trade an account that is not the user's own.
- For anything else about rules (news trading, weekend holds, restricted
  symbols), call the FundedNext connector's `search_knowledge` before acting.
  The knowledge base is the source of truth for rules.

---

## Tools

MT5 tools come from the `metatrader` MCP server, prefixed `mcp__metatrader__`.
FundedNext tools come from the FundedNext connector. Their prefix depends on
the client, so find them by searching tools for "fundednext". If the FundedNext
connector is missing, use the fallback calculations below and say so.

### MT5 (metatrader server)

| Tool | Parameters | Returns |
|------|-----------|---------|
| `get_account_info` | none | balance, equity, profit, margin_level, free_margin, account_type, leverage, currency |
| `get_symbol_price` | `symbol_name` | bid, ask, last, volume, time |
| `get_candles_latest` | `symbol_name`, `timeframe`, `count=100` | CSV candles |
| `get_all_symbols` / `get_symbols` | none / `group` (e.g. `*USD*`) | symbol names |
| `get_all_positions` / `get_positions_by_symbol` / `get_positions_by_id` | none / `symbol` / `id` | CSV: id, time, symbol, type, volume, open, stop_loss, take_profit, profit |
| `get_all_pending_orders` / `..._by_symbol` / `..._by_id` | none / `symbol` / `id` | CSV pending orders |
| `place_market_order` | `symbol`, `volume`, `type` (BUY/SELL) | result. **No SL/TP parameter.** |
| `place_pending_order` | `symbol`, `volume`, `type`, `price`, `stop_loss`, `take_profit` | result. Server picks LIMIT or STOP from the price. |
| `modify_position` | `id`, `stop_loss`, `take_profit` | result |
| `modify_pending_order` | `id`, `price`, `stop_loss`, `take_profit` | result |
| `close_position` | `id` | result |
| `close_all_positions` / `..._by_symbol` / `close_all_profitable_positions` / `close_all_losing_positions` | none / `symbol` | result |
| `cancel_pending_order` / `cancel_all_pending_orders` / `cancel_pending_orders_by_symbol` | `id` / none / `symbol` | result |
| `get_deals` / `get_orders` | `from_date`, `to_date` (`YYYY-MM-DD`), `symbol` | CSV history |

Timeframes: M1 M2 M3 M4 M5 M6 M10 M12 M15 M20 M30 H1 H2 H3 H4 H6 H8 H12 D1 W1 MN1.
Symbol names are broker-specific (`EURUSD`, `EURUSD.m`, ...): always confirm
with `get_symbols` or `get_symbol_price` before trading one.

### FundedNext connector

| Tool | Use |
|------|-----|
| `get_free_trial_overview(account_id)` | Live `objectives.daily_loss.remaining`, `objectives.overall_loss.remaining`, balance, equity, breach status. Use `get_account_overview` for a paid account. |
| `position_size_calculator(symbol, account_balance, entry_price, stop_loss_price, risk_dollar)` | `recommended_lots`, `loss_per_lot` |
| `search_knowledge(query)` | Rules and policies |

---

## The risk gate: run it before every new order

Run every step, in order, and show the numbers. If any step fails, **BLOCK**:
say which step failed and why, and place nothing.

1. **Account check.** `get_account_info`. Confirm the balance roughly matches
   the FundedNext overview's balance. If they are far apart, stop: the MT5
   server may be logged into a different account. Check that the account
   is not breached (`breached` = 1 or `breached_by` set in the FundedNext
   overview) and that the initial balance is below $50,000.
2. **Stop required.** Every new order needs a stop-loss price. A long's stop
   must be below its entry; a short's stop must be above it. No stop means
   BLOCK. Ask the user where the stop goes; never invent one.
3. **Today's loss so far.** Prefer the FundedNext overview:
   loss so far = `target_value` − `remaining` of `objectives.daily_loss`.
   Fallback without the connector: closed P&L of today's deals (`get_deals`
   from the start of the server day, profit + swap + commission) plus the
   floating `profit` of every open position (`get_all_positions`).
4. **Open risk.** For each open position: the loss if it hits its stop,
   minus whatever it already shows as a loss (so nothing is counted twice).
   A position with no stop counts its full volume as unlimited risk: BLOCK
   new entries until it has a stop.
5. **Size.** Risk for this trade = the smaller of the user's requested risk,
   the max risk per trade ($250), and what is left of the personal daily stop
   after steps 3 and 4. Get lots from `position_size_calculator` with that
   `risk_dollar`. Round **down** to the symbol's lot step (0.01 by default).
   If the result is below the minimum lot, BLOCK: the stop is too far for
   the allowed risk. Say so plainly; do not take a bigger risk instead.
   Without the connector: FX pairs are 100,000 units per lot and XAUUSD is
   100 oz per lot. Loss per lot = |entry − stop| × units, converted to USD
   at the current rate. For any other symbol, ask the user for the contract
   size from MT5's Specification window before sizing.
6. **Daily limits.** loss so far + open risk + this trade's risk must be
   ≤ $625 (personal daily stop) and well below $1,250 (FundedNext daily loss
   limit). New trades today < 3. Open positions < 2.
7. **Equity floor.** Equity − open risk − this trade's risk must stay above
   $22,500 (the max-loss floor), plus a $250 buffer.
8. **Ticket.** Only now, show the ticket below and wait.

Exits that reduce risk (closing, partial closes, tightening a stop) are never
blocked by these limits. They still need a yes.

---

## The ticket: wait for yes

Show this, then stop and wait. Place the order only after the user replies
with a clear yes ("yes", "place it", "confirm") to **this** ticket. Anything
else (a question, "maybe", silence, a changed number) is not a yes. If any
number changes, including the price moving enough to change the size, show a
new ticket.

```
ORDER TICKET: needs your yes
  Account:    35526875 (FundedNext Free Trial 25K)
  Order:      BUY 0.20 lot EURUSD, market
  Entry:      ~1.08535 (current ask)
  Stop-loss:  1.08300   (23.5 pips)
  Take-profit:1.09005   (2R)
  Risk:       $47.00 if the stop is hit
  Today:      lost $0.00 | open risk $0.00 | personal stop $625 | FundedNext DLL $1,250
  Worst case today after this trade: $47.00
Reply "yes" to place exactly this order.
```

All prices, sizes and dollar figures must come from tool results, never from
memory or estimates.

---

## Workflows

### Account dashboard
In parallel: `get_account_info`, `get_all_positions`, `get_all_pending_orders`,
and the FundedNext overview. Show balance, equity, today's loss vs the $625
personal stop and the $1,250 DLL, the distance to the $22,500 floor, and each
position with its stop and the loss at its stop.

### Market order
1. Risk gate, ticket, yes.
2. `place_market_order`.
3. Immediately `modify_position` on the new position id (from `data.order` or
   `data.deal`; confirm with `get_positions_by_symbol`) with the ticket's
   stop-loss and take-profit.
4. Read the position back and check the stop is set.
5. **If setting the stop fails, close the position at once with
   `close_position`** and report what happened. An open position without a
   stop is never left in place.

### Pending order (preferred: the stop is attached from the start)
1. Risk gate, ticket, yes.
2. `place_pending_order` with `stop_loss` and `take_profit`.
3. Read it back with `get_pending_orders_by_id`.

### Moving a stop or target
- Tightening a stop, or moving it to breakeven: show old → new, then yes.
- **Never move a stop further from the entry** (that adds risk). Refuse, and
  offer to close part or all of the position instead.

### Closing
- One position: show it (symbol, volume, current P&L), then yes, then
  `close_position`.
- Any `close_all_*` or `cancel_all_*`: first list exactly what it will close
  or cancel, then yes.
- When the user says "flatten" or "get me out", that is the request; show the
  list and ask for the yes once.

### End of the server day
If the user asks to hold positions overnight or over a weekend, check
`search_knowledge` for the rules on their account type first.

---

## Errors

When a tool returns `{"error": true, "message": ...}`, show the message and:
- Invalid symbol: find the right name with `get_symbols`.
- Insufficient margin: show `get_account_info`; suggest a smaller size.
- Market closed: say so; do not queue the order to fire later without a yes.
- Invalid volume: check the minimum lot and lot step.
- Invalid stops: the stop or target is too close to the price; show the
  current bid/ask and ask for a new level.
- Connection error: ask the user to check that MT5 is open, logged in and
  that Algo Trading is on.

Never retry a failed order automatically. Show the error and ask.

---

## Never

- Place, modify or close anything without a yes for that exact action.
- Trade without a stop, or widen a stop.
- Raise the risk to fit a minimum lot size.
- Ask for, repeat or store the MT5 password. It lives only in the MCP
  server's config on the user's computer.
- Present a guess as a price, a size or a dollar amount.
- Promise or predict results. Losing trades are normal; the limits exist so
  that a bad day does not end the account.
