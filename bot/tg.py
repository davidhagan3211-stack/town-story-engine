"""Tiny Telegram helper for the daily-short bot (no extra packages).

    python bot/tg.py send "text"        send a message to TELEGRAM_CHAT_ID
    python bot/tg.py chats              list chats that messaged the bot (to find the chat ID)
    send_video(path_or_file_id, caption) a playable, saveable MP4 (returns Telegram's file_id for re-sending)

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


def keyboard(buttons):
    """[[(label, callback_data), ...], ...] -> Telegram's inline keyboard JSON (data <= 64 bytes)."""
    return json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d[:64]} for t, d in row]
                                           for row in buttons if row]})


def send(text, buttons=None):
    """Send a message (buttons = inline keyboard rows on the last part). Returns the last message's id."""
    chat = os.environ["TELEGRAM_CHAT_ID"]
    text = PREFIX + text
    parts = [text[i:i + 4000] for i in range(0, len(text), 4000)] or [""]   # Telegram's limit is 4096 characters
    mid = None
    for n, part in enumerate(parts):
        extra = {"reply_markup": keyboard(buttons)} if buttons and n == len(parts) - 1 else {}
        res = _call("sendMessage", chat_id=chat, text=part, disable_web_page_preview="true", **extra)
        mid = (res or {}).get("message_id") if isinstance(res, dict) else None
    return mid


def edit(message_id, text, buttons=None):
    """Replace a bot message's text and buttons in place (settings panels). Falls back to a new message."""
    try:
        _call("editMessageText", chat_id=os.environ["TELEGRAM_CHAT_ID"], message_id=message_id,
              text=(PREFIX + text)[:4000], disable_web_page_preview="true",
              **({"reply_markup": keyboard(buttons)} if buttons else {}))
        return message_id
    except SystemExit:          # too old to edit, or nothing changed: just send it
        return send(text, buttons)


def answer(callback_id, text=""):
    """Stop the button's spinner (and show a short toast)."""
    try:
        _call("answerCallbackQuery", callback_query_id=callback_id, text=text[:190])
    except SystemExit as e:
        print(e)


def send_video(video, caption, width=None, height=None, duration=None, thumb=None):
    """Send an MP4 as a playable video (iPhone: tap and hold or Share -> Save Video). `video` is a file path or a
    file_id from an earlier send (instant, no upload). Returns the file_id. Bots may upload at most 50 MB."""
    import mimetypes
    import uuid
    from pathlib import Path
    fields = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "caption": (PREFIX + caption)[:1024],
              "supports_streaming": "true"}
    for k, v in (("width", width), ("height", height), ("duration", duration)):
        if v:
            fields[k] = str(int(v))
    files = {}
    if Path(str(video)).is_file():
        files["video"] = Path(video)
    else:
        fields["video"] = str(video)
    if thumb and Path(thumb).is_file():
        files["thumbnail"] = Path(thumb)
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, path in files.items():
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{path.name}"\r\n'
                 f"Content-Type: {ctype}\r\n\r\n").encode() + path.read_bytes() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendVideo", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                res = json.load(r)["result"]
                return (res.get("video") or res.get("document") or {}).get("file_id")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:200]!r}"
            if e.code in (400, 401, 403, 404, 413):
                break
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Telegram sendVideo failed: {last}")


def skip_old_updates():
    """Mark everything already waiting as read, so only replies sent from now on count."""
    last = _call("getUpdates", offset=-1, timeout=0)
    return last[-1]["update_id"] + 1 if last else 0


def wait_for_reply(offset, deadline, on_button=None):
    """Yield (text, offset) for each message from our chat until the deadline (epoch seconds). A button press whose
    data starts with "pick:" is yielded as its value (the idea list's 1-5 / new / skip buttons); any other button
    press from our chat goes to on_button(callback_query) (the control panel keeps working during a pick)."""
    chat = str(os.environ["TELEGRAM_CHAT_ID"])
    while time.time() < deadline:
        wait = int(max(1, min(50, deadline - time.time())))
        for u in _call("getUpdates", offset=offset, timeout=wait, allowed_updates='["message","callback_query"]'):
            offset = u["update_id"] + 1
            cb = u.get("callback_query")
            if cb:
                if str(((cb.get("message") or {}).get("chat") or {}).get("id")) != chat:
                    continue
                data = cb.get("data") or ""
                if data.startswith("pick:"):
                    answer(cb["id"])
                    yield data[5:], offset
                elif on_button:
                    on_button(cb)
                else:
                    answer(cb["id"], "Busy with the idea list: try again in a minute.")
                continue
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
