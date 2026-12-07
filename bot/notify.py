"""Optional Telegram messages. Does nothing unless TELEGRAM_BOT_TOKEN and
TELEGRAM_CHAT_ID are set."""
import os, requests


def telegram(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text[:4000]}, timeout=20)
        return r.ok
    except requests.RequestException:
        return False
