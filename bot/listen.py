"""Telegram listener for the And Then What control panel (telegram-commands.yml, every 10 minutes).

Answers every command and button (bot/control.py) whenever no idea list is waiting for your reply. Telegram allows
one reader per bot, so it steps aside while a daily-short run's `pick` job is queued or running (that job answers
the commands itself meanwhile), just before a scheduled start, and right after it starts a production itself.
While a video is being written, rendered or uploaded it keeps answering, so /status and /stop work then too.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import control  # noqa: E402
import state as S  # noqa: E402
import tg  # noqa: E402


def pick_waiting(gh):
    """Is a daily-short run's pick job (the one that reads Telegram) queued, running or about to start?"""
    try:
        for r in gh.runs("daily-short.yml", 5):
            if r.get("status") == "completed":
                continue
            jobs = gh.jobs(r["id"])
            pick = [j for j in jobs if j.get("name") == "pick"]
            if pick and pick[0].get("status") != "completed":
                return True
            if not jobs:                    # just created: its pick starts in moments
                made = datetime.fromisoformat(r.get("created_at", "1970-01-01T00:00:00Z").replace("Z", "+00:00"))
                if (datetime.now(timezone.utc) - made).total_seconds() < 300:
                    return True
        return False
    except Exception as e:  # noqa: BLE001
        print(f"run check failed: {e}")
        return True                        # unknown: stay out of its way


def near_slot(st):
    """The last three minutes before a scheduled start: leave Telegram to the pick that atw-slots.yml starts."""
    now = control.uk_now()
    return (now.minute >= 57 and f"{(now.hour + 1) % 24:02d}" in S.settings(st)["slots"]
            and not st.get("paused"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=9)
    ap.add_argument("--chain", action="store_true", help="queue the next listener at the end (no gaps)")
    a = ap.parse_args()
    end = time.time() + a.minutes * 60
    chat = str(os.environ["TELEGRAM_CHAT_ID"])
    panel = control.Panel()
    try:
        tg._call("setMyCommands", commands=json.dumps([{"command": c, "description": d} for c, d in control.COMMANDS]))
    except SystemExit as e:
        print(e)
    offset, checked, aside = None, 0, False
    while time.time() < end - 30:
        if time.time() - checked > 30:
            checked = time.time()
            if pick_waiting(panel.gh) or near_slot(panel.st()):
                print("an idea list is (about to be) reading Telegram: stepping aside")
                aside = True
                break
        params = {"timeout": 20, "allowed_updates": '["message","callback_query"]'}
        if offset:
            params["offset"] = offset
        try:
            ups = tg._call("getUpdates", **params)
        except SystemExit as e:           # 409 = someone else is reading the bot right now
            print(e)
            return
        for u in ups:
            offset = u["update_id"] + 1
            cb = u.get("callback_query")
            if cb:
                if str(((cb.get("message") or {}).get("chat") or {}).get("id")) == chat:
                    panel.safe(panel.handle_button, cb)
                continue
            m = u.get("message") or {}
            text = (m.get("text") or "").strip()
            if str(m.get("chat", {}).get("id")) == chat and text:
                if not panel.safe(panel.handle_text, text):
                    tg.send("Send /menu for the control panel. (Idea numbers count only while an idea list waits.)")
        if panel.dispatched:
            print("started a production: its pick reads Telegram now")
            aside = True
            break
    if offset:
        try:
            tg._call("getUpdates", offset=offset, timeout=0)     # confirm what was read
        except SystemExit as e:
            print(e)
    if a.chain and not aside:
        # keep listening without a gap: GitHub's 10-minute schedule often runs 30+ minutes late. Queued behind
        # this run (same concurrency group), so two listeners never read at once. After a pick, pick.py restarts it.
        try:
            panel.gh.dispatch("telegram-commands.yml", chain="true")
            print("next listener queued")
        except Exception as e:  # noqa: BLE001
            print(f"couldn't queue the next listener (the schedule will): {e}")


if __name__ == "__main__":
    main()
