"""Tiny Telegram helper for the daily-short bot (no extra packages).

    python bot/tg.py send "text"        send a message to TELEGRAM_CHAT_ID
    python bot/tg.py chats              list chats that messaged the bot (to find the chat ID)

Needs TELEGRAM_BOT_TOKEN (and TELEGRAM_CHAT_ID for send/replies).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def _call(method, **params):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    for attempt in range(5):
        try:
            with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", data=data,
                                        timeout=int(params.get("timeout", 0)) + 30) as r:
                return json.load(r)["result"]
        except (urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404):
                raise SystemExit(f"Telegram {method} failed: HTTP {e.code}")
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"Telegram {method}: no answer after 5 tries")


# Every message starts with the channel name: the survive bot ("🧭 NEVER SOLVED") also messages at 16:00, from
# its own Telegram bot, so replies can never mix.
PREFIX = "🎬 AND THEN WHAT\n"


def send(text):
    chat = os.environ["TELEGRAM_CHAT_ID"]
    text = PREFIX + text
    for i in range(0, len(text), 4000):           # Telegram's limit is 4096 characters
        _call("sendMessage", chat_id=chat, text=text[i:i + 4000], disable_web_page_preview="true")


def skip_old_updates():
    """Mark everything already waiting as read, so only replies sent from now on count."""
    last = _call("getUpdates", offset=-1, timeout=0)
    return last[-1]["update_id"] + 1 if last else 0


def wait_for_reply(offset, deadline):
    """Yield (text, offset) for each message from our chat until the deadline (epoch seconds)."""
    chat = str(os.environ["TELEGRAM_CHAT_ID"])
    while time.time() < deadline:
        wait = int(max(1, min(50, deadline - time.time())))
        for u in _call("getUpdates", offset=offset, timeout=wait, allowed_updates='["message"]'):
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            if str(m.get("chat", {}).get("id")) == chat and m.get("text"):
                yield m["text"].strip(), offset
    return


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "send":
        send(sys.argv[2])
    elif cmd == "chats":
        ups = _call("getUpdates", timeout=0)
        print(sorted({(u["message"]["chat"]["id"], u["message"]["chat"].get("type"))
                      for u in ups if "message" in u}) or "no messages yet")
    else:
        sys.exit(__doc__)
