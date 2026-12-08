"""Short Telegram listener for /videos (telegram-commands.yml, every 10 minutes).

Reads the bot only while no daily-short run is starting or running (that run's pick waits for your 1-5 reply and
Telegram allows one reader per bot), so it can never take a pick reply. Ignores everything except /videos.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tg  # noqa: E402
import videos  # noqa: E402

REPO = os.environ.get("GITHUB_REPOSITORY", "davidhagan3211-stack/town-story-engine")


def daily_running():
    """One API call: is any of the newest daily-short runs not finished?"""
    r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/workflows/daily-short.yml/runs?per_page=5",
                        "--jq", "[.workflow_runs[].status]"], capture_output=True, text=True)
    if r.returncode:
        return True                        # unknown: stay out of its way
    return any(st != "completed" for st in json.loads(r.stdout or "[]"))


def near_pick_time():
    """The two minutes before each scheduled start (07/08/15/16:00 UTC): leave Telegram to the pick."""
    t = time.gmtime()
    return t.tm_hour in (6, 7, 14, 15) and t.tm_min >= 57


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=9)
    a = ap.parse_args()
    end = time.time() + a.minutes * 60
    chat = str(os.environ["TELEGRAM_CHAT_ID"])
    try:
        tg._call("setMyCommands", commands=json.dumps([{"command": "videos", "description": "Your recent videos (MP4)"}]))
    except SystemExit as e:
        print(e)
    offset, checked = None, 0
    while time.time() < end - 30:
        if near_pick_time() or (time.time() - checked > 60 and daily_running()):
            print("the daily bot is (about to be) reading Telegram: stepping aside")
            return
        if time.time() - checked > 60:
            checked = time.time()
        params = {"timeout": 25, "allowed_updates": '["message"]'}
        if offset:
            params["offset"] = offset
        try:
            ups = tg._call("getUpdates", **params)
        except SystemExit as e:           # 409 = someone else is reading the bot right now
            print(e)
            return
        for u in ups:
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            text = (m.get("text") or "").strip()
            if str(m.get("chat", {}).get("id")) != chat or not text.lower().startswith("/video"):
                continue
            try:
                r = videos.command(text)
                if r:
                    videos.save_record(r)
            except Exception as e:  # noqa: BLE001
                print(f"/videos failed: {type(e).__name__}: {e}")
                tg.send("Sorry, /videos hit a problem; please try again in a few minutes.")
    if offset:
        tg._call("getUpdates", offset=offset, timeout=0)     # confirm what was read


if __name__ == "__main__":
    main()
