"""Scheduled starts for the daily-short bot (atw-slots.yml, at every possible start hour; owner 2026-12-16:
videos per day + upload times from Telegram /settings).

    python bot/slots.py [--sched "0 7 * * *"] [--dry]

Turns the cron's UTC hour into the UK hour (so British Summer Time needs no edits: the twin cron an hour apart
finds no slot and does nothing), and starts daily-short.yml when that hour is one of your /settings start times,
unless paused or stopped. Each slot starts at most once a day (slots_done in the bot state), so a re-run or a
late cron never makes a second video. Defaults = 08:00 + 16:00, exactly the old schedule.
"""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import state as S  # noqa: E402


def uk_hour(sched, now=None):
    from zoneinfo import ZoneInfo
    now = now or datetime.now(timezone.utc)
    if sched:
        # one cron can list several hours ("0 7,8,11,12 * * *"; atw-slots.yml does): GitHub starts scheduled runs
        # late (25-45 min seen), so take the latest listed hour at or before now, not the clock's hour
        hours = sorted(int(h) for h in sched.split()[1].split(","))
        past = [h for h in hours if h <= now.hour] if len(hours) > 1 else hours
        if past:
            now = now.replace(hour=past[-1], minute=0, second=0, microsecond=0)
        else:                                          # just after midnight UTC: yesterday's last listed hour
            from datetime import timedelta
            now = (now - timedelta(days=1)).replace(hour=hours[-1], minute=0, second=0, microsecond=0)
    uk = now.astimezone(ZoneInfo("Europe/London"))
    return uk.strftime("%Y-%m-%d"), uk.strftime("%H")


def decide(st, day, hour):
    """(start?, reason)"""
    if st.get("stopped"):
        return False, "emergency stop is on"
    if st.get("paused"):
        return False, "paused"
    if hour not in S.settings(st)["slots"]:
        return False, f"{hour}:00 UK is not a start time"
    if f"{day} {hour}" in st.get("slots_done", {}):
        return False, "this slot already started"
    return True, f"{hour}:00 UK slot"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sched", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    day, hour = uk_hour(a.sched)
    store = S.store()
    out = {}

    def fn(st):
        go, why = decide(st, day, hour)
        out.update(go=go, why=why)
        if go and not a.dry:
            st.setdefault("slots_done", {})[f"{day} {hour}"] = datetime.now(timezone.utc).strftime("%H:%M")
            for k in sorted(st["slots_done"])[:-60]:          # keep a month
                del st["slots_done"][k]
    store.transact(fn, f"slot {day} {hour}")
    print(f"{day} {hour}:00 UK: {'START' if out['go'] else 'no'} ({out['why']})")
    if out["go"] and not a.dry:
        import control
        label = {"08": "Morning (08:00)", "12": "Midday (12:00)", "16": "Afternoon (16:00)",
                 "20": "Evening (20:00)"}.get(hour, f"{hour}:00")
        control.Gh().dispatch("daily-short.yml", upload="true", slot=label)


if __name__ == "__main__":
    main()
