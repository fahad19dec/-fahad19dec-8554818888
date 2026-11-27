# Trade your FundedNext MT5 trial from Claude (Windows)

This connects Claude Desktop on your Windows PC to the MT5 terminal on the
same PC, using [metatrader-mcp-server](https://github.com/ariadng/metatrader-mcp-server)
(MIT), plus the `fundednext-mt5` skill in this folder. The skill checks your
stop, size and daily loss before every trade and waits for your yes.

It only works on Windows: MetaQuotes publishes the `MetaTrader5` Python
package for Windows only.

FundedNext allows bots and automated tools on accounts **below $50,000**. Your
25K free trial (35526875) qualifies. Do not use this on a $50K or larger
account.

## 1. MT5

1. Install MetaTrader 5. Use the download link in your FundedNext dashboard,
   or the standard one from metatrader5.com.
2. Log in: login `35526875`, server `FundedNext-Server3`, with the password
   from your FundedNext trial email.
3. Tools > Options > Expert Advisors: tick **Allow algorithmic trading**,
   then OK.
4. Leave MT5 open while you trade from Claude.

## 2. The MCP server

1. Install Python 3.10 or newer from python.org. Tick "Add python.exe to
   PATH" in the installer.
2. Open Command Prompt and run:

   ```bash
   pip install metatrader-mcp-server
   ```

## 3. Claude Desktop

1. Install Claude Desktop and sign in with your Claude account. The FundedNext
   connector you added on claude.ai works there too.
2. Open `%APPDATA%\Claude\claude_desktop_config.json` (create it if missing).
3. Paste in the contents of `claude_desktop_config.example.json` from this
   folder, and replace `PUT_YOUR_MT5_PASSWORD_HERE` with your MT5 password.
   If the file already has an `"mcpServers"` section, add the `"metatrader"`
   entry inside it.
   - Type the password only into this file on your PC. Never paste it into a
     chat.
   - If MT5 is installed somewhere other than
     `C:\Program Files\MetaTrader 5\`, add
     `"--path", "C:\\path\\to\\terminal64.exe"` to the `args` list.
4. Copy the `fundednext-mt5` folder (the one with `SKILL.md` in it) into
   `%APPDATA%\Claude\skills\`, so the file ends up at
   `%APPDATA%\Claude\skills\fundednext-mt5\SKILL.md`.
   Alternatively, upload it as a skill in Claude's settings (Capabilities >
   Skills).
5. Fully quit and restart Claude Desktop.

## 4. Settings in Claude Desktop

When Claude Desktop asks permission to use a `metatrader` tool that places,
modifies, closes or cancels orders, choose **Allow once**, never "Always
allow". That permission card is then a second check after your yes in the
chat. Read-only tools (prices, candles, positions, account info) are fine to
always allow.

## 5. Try it

Start a new chat and type:

1. `/fundednext-mt5 show my account dashboard`
2. `what's the EURUSD price?`
3. A first small trade, e.g. `buy EURUSD with a stop 20 pips below, risk $25`.
   Claude shows a ticket with the size, stop, target and dollar risk. Reply
   `yes` only if every number is right.

## Your limits (in the skill)

| | |
|---|---|
| FundedNext daily loss limit | $1,250 (resets 00:00 server time, GMT+2 / GMT+3) |
| FundedNext max loss | $2,500, equity must stay above $22,500 |
| Personal max risk per trade | $250 |
| Personal daily stop | $625 lost, no more new trades that day |
| Max trades per day / open positions | 3 / 2 |

Change them in the "The account" section of `fundednext-mt5/SKILL.md`.

Not financial advice. Most day traders lose money, and a stop can fill past
its price in a fast market.
