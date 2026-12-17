# AI Trading System — MT5 Orchestrator (Dashboard + Telegram Control)

Fully automatic **MetaTrader 5 (MT5)** AI trading system — designed around a 15-agent
architecture. This repository currently contains the **control & monitoring layer**:
a live terminal dashboard, a Telegram control bot (buttons + commands), and a
save-once key manager. The trading agents (market scan → analysis → decision → risk
→ execution → learning) are the next phase and will plug into the orchestrator loop.

> ⚠️ **Not financial advice.** Trading involves substantial risk of loss. Use on a
> demo account first and only risk money you can afford to lose.

---

## Features (current)

- **Live terminal dashboard** — refreshes every 10s with cycle count, mode, and
  status of all configured services (MT5, AI providers, news/data APIs, Telegram).
- **Telegram control** (works even when the terminal is closed):
  - Buttons: `📊 Status`, `🔑 Keys`, `▶️ Resume`, `⏸ Pause`, `🔄 Refresh`, `🛑 Stop`
  - Commands: `/start`, `/status`, `/keys`, `/pause`, `/resume`, `/stop`, `/help`
  - Auto status card every 5 cycles.
- **Headless mode** (`ORCH_HEADLESS=1`) with file logging — meant to run 24/7 as a
  Windows scheduled task, independent of your SSH/Termux session.
- **Key manager** (`savekey.py`) — save each API key once into `.env` (chmod 600),
  view status without revealing values.

## Project layout

```
agent_orchestrator.py   # dashboard loop + Telegram control bot
savekey.py              # save/update keys in .env
.env.example            # template — copy to .env (never commit .env)
```

## Requirements

- Python 3.8+ (standard library only — no pip installs needed for the current layer)
- MT5 terminal + Windows VPS for live trading (MT5 Python package comes in the next phase)
- A Telegram bot (`TELEGRAM_BOT_TOKEN` from @BotFather) and your `TELEGRAM_CHAT_ID`

## Quick start

```bash
git clone https://github.com/kasniyanitesh3-stack/ai-trading-system.git
cd ai-trading-system
cp .env.example .env

# Save keys one by one (values are hidden when you list status)
python3 savekey.py MT5_LOGIN 12345678
python3 savekey.py GEMINI_API_KEY your_key_here
python3 savekey.py TELEGRAM_BOT_TOKEN 123456:ABC...
python3 savekey.py TELEGRAM_CHAT_ID 123456789
python3 savekey.py            # show saved/empty status

python3 agent_orchestrator.py
```

### Run 24/7 on Windows VPS (independent of SSH/Termux)

```cmd
cd /d C:\Users\Administrator\ai-trading-system

echo @echo off > run.bat
echo cd /d C:\Users\Administrator\ai-trading-system >> run.bat
echo set ORCH_HEADLESS=1 >> run.bat
echo python agent_orchestrator.py >> run.bat

schtasks /create /tn "AITradingBot" /tr "C:\Users\Administrator\ai-trading-system\run.bat" /sc onstart /ru Administrator /rp * /f
schtasks /run /tn "AITradingBot"
```

Useful:

| Action | Command |
|---|---|
| Stop bot | `schtasks /end /tn "AITradingBot"` |
| Start bot | `schtasks /run /tn "AITradingBot"` |
| Remove task | `schtasks /delete /tn "AITradingBot" /f` |
| View log | `powershell -Command "Get-Content C:\Users\Administrator\ai-trading-system\agent_orchestrator.log -Tail 20"` |

## Telegram setup

1. Create a bot via **@BotFather** → copy the token into `TELEGRAM_BOT_TOKEN`.
2. Send any message (e.g. `/start`) to your bot, then get your chat id from
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and save it as `TELEGRAM_CHAT_ID`.
3. Restart the bot — the first message with buttons arrives automatically.

> If your network cannot resolve `api.telegram.org`, Telegram will not work from that
> machine. Use a VPS/network where Telegram is reachable.

## Design: 15-agent architecture (roadmap)

| # | Agent | Role |
|---|---|---|
| 1 | Master Orchestrator | Runs cycles, coordinates agents, enforces state |
| 2 | Broker & Symbol Intelligence | Detects MT5 broker and all available symbols (`N`) |
| 3 | Market Scanner & Ranking | Scans all `N` symbols, ranks best setups (no first-match) |
| 4 | Market Data | OHLCV / ticks / order-flow data collection |
| 5 | Technical Analysis | Market Structure, SMC/ICT, volume profile, heatmap, delta, footprint, order flow |
| 6 | News & Sentiment | News + sentiment scoring |
| 7 | Economic / Event | Macro calendar & event risk |
| 8 | Trade Decision | Combines TA + news into setups (symbol, side, entry, SL, TP1, TP2) |
| 9 | Risk Management | Lot sizing, margin/free-margin/margin-level, daily loss limit, kill-switch |
| 10 | Portfolio Correlation & Exposure | Exposure caps, correlation checks |
| 11 | Execution | Places orders with SL; only when existing trade is protected |
| 12 | Position Management | SL → entry+buffer after TP1; → TP1 after TP2; structure/ATR trailing; unlimited runner TP |
| 13 | Post-Trade Review & Learning | Journal reason/outcome/MAE/MFE/lesson feedback |
| 14 | Data Cleanup & Retention | Removes stale temp/cache/duplicate/log data; keeps journal/P&L/learning/.env |
| 15 | Monitoring & Alert | Dashboard + Telegram live cards and alerts |

### Risk & trade rules (planned behavior)

- Scan broker first → total available symbols `N` → analyze all `N` symbols, pick best setup(s).
- After TP1: SL moves to **entry + buffer**. After TP2: SL moves to **TP1**. Then keep protecting.
- No fixed final TP for runners — trail by structure / ATR / reversal weakness.
- New trade only when existing trades are protected (SL at entry+buffer) and margin/margin-level is safe.
- Guarded by: free margin, margin level, exposure, correlation, daily loss limit, kill-switch.
- Every closed trade written to journal with reason, outcome, MAE/MFE, and lessons fed back.

## Security

- `.env` is git-ignored and never committed. Only `.env.example` is tracked.
- `savekey.py` writes `.env` with `0600` permissions and hides values in status output.
- If a key/token was ever exposed, **rotate it** at the provider immediately.

## Roadmap

- [x] Live dashboard + Telegram control + key manager
- [ ] MT5 broker connection & symbol universe scan
- [ ] Market data + TA (structure/SMC/volume profile/order flow)
- [ ] News & event agents
- [ ] Decision + risk + execution + position management
- [ ] Learning journal + cleanup agent

## License

MIT
