import os
import sys
import re
import time
import json
import logging
import threading
from datetime import datetime
import urllib.request
import urllib.parse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
if not os.path.exists(ENV_PATH):
    ENV_PATH = os.path.expanduser("~/ai-trading-system/.env")

_log_handlers = [logging.FileHandler(os.path.join(BASE_DIR, "agent_orchestrator.log"), encoding="utf-8")]
if sys.stdout is not None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    _log_handlers.append(logging.StreamHandler(sys.stdout))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [Agent Orchestrator] - %(levelname)s - %(message)s",
    handlers=_log_handlers,
)

HAS_CONSOLE = sys.stdout is not None and os.environ.get("ORCH_HEADLESS", "") != "1"

STATE = {
    "running": True,      # process loop alive
    "paused": False,      # pause scanning/execution
    "cycle": 0,
    "last_error": "",
    "last_telegram_error": "",
    "last_update_id": 0,
}
STATE_LOCK = threading.RLock()


def load_env():
    status = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    status[k] = v.strip()
    return status


def show(key, status):
    return "✅ ACTIVE" if status.get(key) else "❌ EMPTY"


def tg_api(token, method, payload, timeout=20):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send_telegram(status, text, with_buttons=True):
    token = status.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = status.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        with STATE_LOCK:
            STATE["last_telegram_error"] = "Telegram token/chat_id missing in .env"
        return False
    payload = {"chat_id": chat_id, "text": text}
    if with_buttons:
        payload["reply_markup"] = {
            "keyboard": [
                [{"text": "📊 Status"}, {"text": "🔑 Keys"}],
                [{"text": "▶️ Resume"}, {"text": "⏸ Pause"}],
                [{"text": "🔄 Refresh"}, {"text": "🛑 Stop"}],
            ],
            "resize_keyboard": True,
        }
    try:
        tg_api(token, "sendMessage", payload)
        with STATE_LOCK:
            STATE["last_telegram_error"] = ""
        return True
    except Exception as e:
        with STATE_LOCK:
            STATE["last_telegram_error"] = str(e)
        logging.warning("Telegram send failed: %s", e)
        return False


def build_status_text(status):
    with STATE_LOCK:
        cycle = STATE["cycle"]
        paused = STATE["paused"]
        running = STATE["running"]
        last_tg_err = STATE["last_telegram_error"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode = "PAUSED" if paused else ("RUNNING" if running else "STOPPED")
    ready = all(status.get(k) for k in ["MT5_LOGIN", "GEMINI_API_KEY", "FINNHUB_API_KEY"])
    lines = [
        "🤖 ORCHESTRATOR LIVE CARD",
        "━━━━━━━━━━━━━━━━━━━",
        f"🗓️ Date: {now}",
        f"🔢 Cycle: {cycle}",
        f"⚙️ Mode: {mode}",
        f"✅ MT5: {show('MT5_LOGIN', status)}",
        f"✅ Gemini: {show('GEMINI_API_KEY', status)}",
        f"✅ OpenRouter: {show('OPENROUTER_API_KEY', status)}",
        f"✅ Groq: {show('GROQ_API_KEY', status)}",
        f"✅ Finnhub: {show('FINNHUB_API_KEY', status)}",
        f"✅ TwelveData: {show('TWELVE_DATA_API_KEY', status)}",
        f"✅ NewsData.io: {show('NEWSDATA_IO_API_KEY', status)}",
        f"✅ Tinyfish: {show('TINYFISH_API_KEY', status)}",
        f"✅ Telegram: {show('TELEGRAM_BOT_TOKEN', status)}",
        f"📊 Scans: {cycle} (Live)",
        f"🧠 Decision/Execution: {'READY' if ready else 'BLOCKED (keys missing)'}",
    ]
    if last_tg_err:
        lines.append(f"⚠️ Telegram issue: {last_tg_err}")
    lines.append("━━━━━━━━━━━━━━━━━━━")
    lines.append("Buttons: Status / Keys / Pause / Resume / Refresh / Stop")
    return "\n".join(lines)


def build_keys_text(status):
    keys = [
        "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER", "MT5_TERMINAL_PATH",
        "GEMINI_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY",
        "FINNHUB_API_KEY", "TWELVE_DATA_API_KEY", "FRED_API_KEY",
        "NEWSDATA_IO_API_KEY", "TINYFISH_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    ]
    lines = ["🔑 KEYS STATUS", "━━━━━━━━━━━━━━━━━━━"]
    for k in keys:
        lines.append(f"{show(k, status)}  {k}")
    return "\n".join(lines)


def _norm(t):
    t = (t or "").strip().lower().replace("/", " ")
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return " ".join(t.split())


def handle_command(text, status):
    t = _norm(text)
    with STATE_LOCK:
        if t in ["start", "hi", "hello", "hey"]:
            STATE["paused"] = False
            STATE["running"] = True
            msg = "👋 Bot online. Buttons use karo.\n\n" + build_status_text(status)
        elif t in ["resume", "play", "run"]:
            STATE["paused"] = False
            STATE["running"] = True
            msg = "▶️ System RESUMED. Scanning active."
        elif t in ["pause", "stop scan"]:
            STATE["paused"] = True
            msg = "⏸ System PAUSED. No new scans/trades until Resume."
        elif t in ["stop", "shutdown"]:
            STATE["running"] = False
            msg = "🛑 System STOP requested. Bot will stop safely."
        elif t in ["status", "refresh", "card"]:
            msg = build_status_text(status)
        elif t in ["keys", "key"]:
            msg = build_keys_text(status)
        elif t in ["help", "commands"]:
            msg = (
                "🤖 Commands / Buttons\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                "/status - live card\n"
                "/keys - keys status\n"
                "/pause - pause scanning\n"
                "/resume - resume scanning\n"
                "/stop - stop bot safely\n"
                "/help - this help"
            )
        else:
            msg = "Command samajh nahi aaya. Buttons use karo ya /help likho."
    send_telegram(status, msg, with_buttons=True)


def telegram_poll_loop():
    logging.info("Telegram control loop started.")
    while True:
        try:
            status = load_env()
            token = status.get("TELEGRAM_BOT_TOKEN", "")
            chat_id = status.get("TELEGRAM_CHAT_ID", "")
            if not token:
                time.sleep(5)
                continue
            with STATE_LOCK:
                offset = STATE["last_update_id"] + 1
            # Long-poll: Telegram 10s hold, socket timeout 30s (no clash = no timeout errors)
            resp = tg_api(token, "getUpdates", {"timeout": 10, "offset": offset}, timeout=30)
            with STATE_LOCK:
                STATE["last_telegram_error"] = ""
            for upd in resp.get("result", []):
                upd_id = upd.get("update_id", 0)
                with STATE_LOCK:
                    if upd_id > STATE["last_update_id"]:
                        STATE["last_update_id"] = upd_id
                msg = upd.get("message") or upd.get("edited_message") or {}
                from_chat = str((msg.get("chat") or {}).get("id", ""))
                text = msg.get("text", "")
                # Only respond to configured chat_id if set
                if chat_id and from_chat and from_chat != str(chat_id):
                    continue
                if text:
                    logging.info("Telegram command received: %s", text)
                    try:
                        handle_command(text, status)
                    except Exception as he:
                        logging.warning("Command handler error: %s", he)
                        send_telegram(status, f"⚠️ Command error: {he}", with_buttons=True)
            with STATE_LOCK:
                running = STATE["running"]
            if not running:
                # still allow one last cycle to exit gracefully
                time.sleep(1)
        except Exception as e:
            with STATE_LOCK:
                STATE["last_telegram_error"] = str(e)
            logging.warning("Telegram poll error: %s", e)
            time.sleep(5)


def render_dashboard(status):
    with STATE_LOCK:
        cycle = STATE["cycle"]
        paused = STATE["paused"]
        running = STATE["running"]
        tg_err = STATE["last_telegram_error"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode = "PAUSED" if paused else ("RUNNING" if running else "STOPPING")
    ready = all(status.get(k) for k in ["MT5_LOGIN", "GEMINI_API_KEY", "FINNHUB_API_KEY"])
    if not HAS_CONSOLE:
        logging.info(
            "Cycle %s | mode=%s | ready=%s | tg_err=%s",
            cycle, mode, ready, tg_err or "-",
        )
        return
    print("\033[2J\033[H", end="")
    print("=" * 52)
    print("  🤖 AI TRADING ORCHESTRATOR DASHBOARD")
    print("=" * 52)
    print(f"  Cycle : {cycle}")
    print(f"  Time  : {now}")
    print(f"  Mode  : {mode}")
    print("-" * 52)
    print(f"  [Node 1] MT5             : {show('MT5_LOGIN', status)}")
    print(f"  [Node 2] Gemini          : {show('GEMINI_API_KEY', status)}")
    print(f"  [Node 3] OpenRouter      : {show('OPENROUTER_API_KEY', status)}")
    print(f"  [Node 4] Groq            : {show('GROQ_API_KEY', status)}")
    print(f"  [Node 5] Finnhub         : {show('FINNHUB_API_KEY', status)}")
    print(f"  [Node 6] TwelveData      : {show('TWELVE_DATA_API_KEY', status)}")
    print(f"  [Node 7] NewsData.io     : {show('NEWSDATA_IO_API_KEY', status)}")
    print(f"  [Node 8] Tinyfish        : {show('TINYFISH_API_KEY', status)}")
    print(f"  [Node 9] Telegram        : {show('TELEGRAM_BOT_TOKEN', status)}")
    print("-" * 52)
    print(f"  Decision/Execution       : {'READY' if ready else 'BLOCKED (keys missing)'}")
    if tg_err:
        print(f"  Telegram warning         : {tg_err}")
    print("=" * 52)
    print("\n  Telegram buttons: Status / Keys / Pause / Resume / Refresh / Stop")
    print("  Terminal: Ctrl+C to stop.\n")


def main():
    status = load_env()
    send_telegram(status, "🚀 Orchestrator online.\nTelegram control ready. Buttons neeche diye hain.", with_buttons=True)
    t = threading.Thread(target=telegram_poll_loop, daemon=True)
    t.start()

    while True:
        with STATE_LOCK:
            running = STATE["running"]
            paused = STATE["paused"]
        if not running:
            status = load_env()
            send_telegram(status, "🛑 Orchestrator stopped safely.", with_buttons=True)
            render_dashboard(status)
            logging.info("Stopped by Telegram/command.")
            break

        status = load_env()
        if not paused:
            with STATE_LOCK:
                STATE["cycle"] += 1
                cycle = STATE["cycle"]
            # Yahan actual agent logic connect hoga (MT5 scan/decision/execution)
            logging.info("Cycle %s completed.", cycle)
            # Har 5 cycle par auto status card bhejo (spam kam ho)
            if cycle == 1 or cycle % 5 == 0:
                send_telegram(status, build_status_text(status), with_buttons=True)
        else:
            logging.info("Paused: waiting for Resume command.")

        render_dashboard(status)
        time.sleep(10)


if __name__ == "__main__":
    main()
