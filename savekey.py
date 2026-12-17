"""Save/update API keys in .env without re-entering all of them.

Usage:
    python3 savekey.py KEY VALUE
    python3 savekey.py            # show status (values hidden)
"""
import os
import sys

env = os.path.expanduser("~/ai-trading-system/.env")

all_keys = [
    "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER", "MT5_TERMINAL_PATH",
    "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY",
    "FINNHUB_API_KEY", "TWELVE_DATA_API_KEY",
    "FRED_API_KEY", "NEWSDATA_IO_API_KEY", "TINYFISH_API_KEY",
    "TRADING_ECONOMICS_API_KEY",
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
]

os.makedirs(os.path.dirname(env), exist_ok=True)
open(env, "a").close()
os.chmod(env, 0o600)


def read():
    d = {}
    for line in open(env, encoding="utf-8"):
        line = line.rstrip("\n")
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v
    return {k: d.get(k, "") for k in all_keys}


d = read()

if len(sys.argv) < 3:
    print("Use: python3 savekey.py KEY VALUE")
    print("Example: python3 savekey.py FINNHUB_API_KEY apni_key\n")
    print("Status (saved keys hidden):")
    for k in all_keys:
        print(f"  {k} = {'**** (saved)' if d.get(k) else '(empty)'}")
    raise SystemExit(0)

key = sys.argv[1].strip()
if key not in all_keys:
    print("Not allowed: " + key)
    raise SystemExit(1)

val = " ".join(sys.argv[2:]).strip()
d[key] = val

with open(env, "w", encoding="utf-8") as f:
    for k in all_keys:
        f.write(f"{k}={d.get(k, '')}\n")

os.chmod(env, 0o600)
print("Saved: " + key + " (baaki keys safe hain)")
