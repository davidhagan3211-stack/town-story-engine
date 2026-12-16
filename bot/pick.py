"""Job 1 of the daily-short bot: make 5 scored ideas, ask on Telegram, write the chosen one.

    python bot/pick.py --out bot_out/idea.json [--wait-minutes 60] [--idea "In this town, ..."]

1. Mixes random place x trigger x consequence seeds (bot/seeds/), skipping seed sets already in used_ideas.txt.
2. Claude Code (headless, read-only tools) turns them into 5 "In this town..." ideas scored with the
   town-story-scripts scorecard (0-22), never repeating anything in used_ideas.txt or videos/.
3. Sends them to Telegram and waits for "1".."5", "skip" or "new" (new = 5 fresh ideas, the wait restarts).
   No reply before the deadline = the top score.
Writes the chosen idea as JSON to --out and "name=" / "skip=" lines to $GITHUB_OUTPUT.
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ROOT / "bot" / "seeds"
USED = ROOT / "used_ideas.txt"
MAX_NEW = 3   # how many times "new" may restart the list in one run


def seed_lines(name):
    return [l.strip() for l in (SEEDS / name).read_text().splitlines() if l.strip() and not l.startswith("#")]


def used_lines():
    return [l.strip() for l in USED.read_text().splitlines() if l.strip() and not l.startswith("#")] if USED.exists() else []


def taken_names():
    names = {p.name for p in (ROOT / "videos").iterdir() if p.is_dir()}
    names |= {l.split("|")[1].strip() for l in used_lines() if l.count("|") >= 2}
    return names


def make_combos(n, rng, avoid):
    places, triggers, cons = seed_lines("places.txt"), seed_lines("triggers.txt"), seed_lines("consequences.txt")
    out, seen = [], set()
    for _ in range(n * 20):
        p, t, c = rng.choice(places), rng.choice(triggers), rng.choice(cons)
        key = f"{t} / {c}"
        if key in seen or any(t in u and c in u for u in avoid):
            continue
        seen.add(key)
        out.append({"place": p.split("|")[0].strip(), "set": p.split("|")[1].strip(), "trigger": t, "consequence": c})
        if len(out) == n:
            break
    return out


PROMPT = """You are pitching ideas for a YouTube Shorts / TikTok channel of vertical "In this town..." Roblox-style
story videos (60 s, ~125 words, first-person narrator, blocky characters). Read
.claude/skills/town-story-scripts/SKILL.md (sections 5-6 and the scorecard) first.

Here are {n} random seed combinations (place / trigger / consequence). Most are weak on purpose: use them as
sparks. Merge, twist or improve them; you may keep only the trigger or only the consequence.
{combos}

Already made (never repeat the premise, the hook action or the twist of any of these):
{used}
Also never pitch the stock ideas everyone using this engine gets: spelling bee -> turned into a bug, last kid
out is locked in school, sneaking a cookie makes you float away.

Make exactly 5 strong, different ideas. Each one:
- first_line: "In this town, ..." with the rule AND its consequence, 12 words or fewer.
- built for retention (creative standard 2, user 2026-12-08): the rule's most extreme moment can be SHOWN in the
  first 2 seconds; the consequences can escalate on screen into something huge (filling rooms, knocking things
  over, trapping people, the whole town involved); there is an unexpected complication around the middle (a
  betrayal, a rival, the fix backfiring, an embarrassing reveal, a hard choice); and the ending is a satisfying
  payoff or a twist nobody predicts. A loophole ending is allowed but no longer the default: vary the endings.
- avoid the worn pattern rule -> break rule -> punishment -> loophole -> solution unless the idea is unusually good.
{lessons}- every place must be one of these engine sets: school_hall, school_hall_night, cafeteria, school_front,
  driveway, bedroom, park, playground, dining_room, doctor_office, maze_hall, north_pole, baseplate.
- score it honestly with the 11-question scorecard (0-22). Spread the scores; don't give everything 18.

Answer with ONLY a JSON array, no other text:
[{{"name": "short_snake_case_folder_name", "title": "2-4 word title", "first_line": "...",
   "story": "2 sentences: who is in trouble and how it escalates", "loophole": "the complication and the twist or
   payoff (a loophole only if it is the best ending)", "last_line": "...",
   "sets": ["cafeteria", "..."], "seeds": "place / trigger / consequence it came from", "score": 17,
   "why": "one line: the strongest and weakest scorecard points"}}, ...]
"""


def claude_ideas(combos, used):
    lp = ROOT / "bot" / "lessons.md"            # what real YouTube retention taught us (bot/retention.py)
    lessons = ("- what our real retention data says (follow it):\n" + lp.read_text()[:2500] + "\n") if lp.exists() else ""
    prompt = PROMPT.format(lessons=lessons, n=len(combos), combos="\n".join(f"- {c['place']} / {c['trigger']} / {c['consequence']}"
                                                           for c in combos),
                           used="\n".join(f"- {u}" for u in used) or "- (nothing yet)")
    for attempt in range(3):
        r = subprocess.run(["claude", "-p", prompt, "--output-format", "json", "--max-turns", "25",
                            "--allowedTools", "Read,Glob,Grep"], cwd=ROOT, capture_output=True, text=True,
                           timeout=900)
        try:
            text = json.loads(r.stdout)["result"]
            ideas = json.loads(text[text.index("["): text.rindex("]") + 1])
            ideas = [i for i in ideas if isinstance(i, dict) and i.get("first_line") and i.get("name")]
            if len(ideas) >= 5:
                return ideas
        except (ValueError, KeyError, TypeError):
            pass
        if "usage_limit_reached" in r.stdout or "hit your" in r.stdout and "limit" in r.stdout:
            raise ClaudeLimit(r.stdout)
        print(f"Claude's answer couldn't be read (try {attempt + 1}): {r.stdout[-500:]} {r.stderr[-500:]}")
    raise SystemExit("Claude didn't return 5 ideas")


class ClaudeLimit(Exception):
    """The shared Claude plan's 5-hour limit (the answer says e.g. "resets 6:10pm (UTC)")."""


def reset_wait(text, now=None):
    """Seconds until the limit resets (from "resets 6:10pm (UTC)"), or None if unreadable."""
    m = re.search(r"resets\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)\s*\(UTC\)", text, re.I)
    if not m:
        return None
    h = int(m[1]) % 12 + (12 if m[3].lower() == "pm" else 0)
    now = now or time.time()
    t = time.gmtime(now)
    target = now - (t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec) + h * 3600 + int(m[2] or 0) * 60
    if target <= now:
        target += 86400
    return target - now + 120                       # two minutes' margin


def serve(panel, seconds):
    """Answer the control panel (this job owns Telegram) for `seconds`, instead of sleeping."""
    if panel is None:
        time.sleep(seconds)
        return
    offset = tg.skip_old_updates()
    for text, offset in tg.wait_for_reply(offset, time.time() + seconds, lambda cb: panel.safe(panel.handle_button, cb)):
        if not panel.safe(panel.handle_text, text):
            tg.send("I'm waiting for the Claude limit to reset; /status shows when. Commands work meanwhile.")
    tg._call("getUpdates", offset=offset, timeout=0)


def ideas_when_ready(combos, used, budget_s=200 * 60, panel=None):
    """claude_ideas, but a plan limit waits for the reset (and says so) instead of failing the slot."""
    start = time.time()
    while True:
        try:
            return claude_ideas(combos, used)
        except ClaudeLimit as e:
            wait = reset_wait(str(e))
            left = budget_s - (time.time() - start)
            if wait is None or wait > left:
                tg.send("⏸ The Claude plan's 5-hour limit is reached and it won't reset in time, so no video "
                        "this slot. The next slot runs as usual (/status).")
                return None
            tg.send(f"⏸ The Claude plan's 5-hour limit is reached (shared with your other projects). I'll make "
                    f"the ideas when it resets, in about {round(wait / 60)} min.")
            serve(panel, wait)


def clean(ideas):
    taken = taken_names()
    out = []
    for i in ideas:
        base = re.sub(r"[^a-z0-9_]+", "_", str(i["name"]).lower()).strip("_")[:30] or "story"
        name, k = base, 2
        while name in taken:
            name, k = f"{base}_{k}", k + 1
        taken.add(name)
        i["name"] = name
        try:
            i["score"] = int(i.get("score", 0))
        except (TypeError, ValueError):
            i["score"] = 0
        out.append(i)
    return sorted(out, key=lambda i: -i["score"])[:5]


def message(ideas, wait_min, slot):
    lines = [f"🎬 {slot}: 5 ideas for today's video\n"]
    for n, i in enumerate(ideas, 1):
        lines.append(f"{n}. [{i['score']}/22] {i.get('title', '')}\n{i['first_line']}\n"
                     f"   {i.get('story', '')}\n   Loophole: {i.get('loophole', '')}\n   Ends: {i.get('last_line', '')}\n")
    lines.append(f"Reply 1-5 to pick, \"new\" for 5 fresh ideas, or \"skip\" for no video.\n"
                 f"No reply in {wait_min} min = #1.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--wait-minutes", default="", help="blank = your /settings (0 = choose the top idea)")
    ap.add_argument("--idea", default="", help="skip the list: use this premise")
    ap.add_argument("--name", default="", help="folder name for --idea")
    ap.add_argument("--slot", default="Today")
    a = ap.parse_args()
    gh_out = open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a")
    rng = random.Random()
    import control                                  # the Telegram control panel keeps working during the pick
    import state as S
    panel = control.Panel()
    if str(a.wait_minutes).strip() == "":
        a.wait_minutes = S.settings(S.load_safe())["pick_wait"]
    a.wait_minutes = float(a.wait_minutes)

    if a.idea.strip():
        words = re.sub(r"(?i)^in this (town|world),?\s*", "", a.idea.strip()).split()
        first = re.split(r"(?<=[.!?])\s", a.idea.strip())[0].rstrip(".!?")   # the rule = the first sentence
        choice = clean([{"name": a.name.strip() or "_".join(words[:3]), "title": first, "first_line": a.idea.strip(),
                         "seeds": "your own idea", "score": 0}])[0]
        how = "your own idea"
    else:
        choice = None
        for round_ in range(MAX_NEW + 1):
            raw = ideas_when_ready(make_combos(30, rng, used_lines()), used_lines(), panel=panel)
            if raw is None:
                print("skip=true", file=gh_out)
                return
            ideas = clean(raw)
            if a.wait_minutes <= 0:                       # /settings: idea choice automatic
                tg.send(message(ideas, 0, a.slot).rsplit("\n", 2)[0] + "\n\n🤖 Automatic choice is on: making #1.")
                choice, how = ideas[0], "automatic (your settings)"
                break
            offset = tg.skip_old_updates()
            tg.send(message(ideas, int(a.wait_minutes), a.slot),
                    [[(str(n), f"pick:{n}") for n in range(1, len(ideas) + 1)],
                     [("🔄 5 new ideas", "pick:new"), ("⏭ Skip this one", "pick:skip")]])
            deadline, reply = time.time() + a.wait_minutes * 60, None
            for text, offset in tg.wait_for_reply(offset, deadline, lambda cb: panel.safe(panel.handle_button, cb)):
                t = text.lower().strip(" .!#")
                if t in {"1", "2", "3", "4", "5"} and int(t) <= len(ideas):
                    reply = int(t); break
                if t in {"skip", "new"}:
                    reply = t; break
                if text.startswith("/") or (panel.st().get("pending") or {}).get("what") == "custom":
                    panel.safe(panel.handle_text, text)   # every command works here too, then keep waiting
                    continue
                tg.send('Reply with a number 1-5, "new" or "skip" (or tap a button).')
            tg._call("getUpdates", offset=offset, timeout=0)       # mark the reply as read
            if reply == "skip":
                tg.send("OK, no video this time. 👍")
                print("skip=true", file=gh_out)
                return
            if reply == "new":
                if round_ == MAX_NEW:
                    tg.send(f"That's the most fresh lists for one run, so I'll make #1: {ideas[0]['title']}")
                    choice, how = ideas[0], "auto (list limit)"
                    break
                tg.send("Making 5 fresh ideas... 🔄")
                continue
            choice, how = (ideas[reply - 1], f"you picked #{reply}") if reply else (ideas[0], "no reply: top score")
            break

    choice["picked"] = how
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(choice, indent=2))
    tg.send(f"✅ Making \"{choice.get('title') or choice['first_line']}\" ({how}).\n{choice['first_line']}\n\n"
            f"Script + staging now, then about 40 min of drawing. I'll send the links when it's up (~1.5 h).")
    print(f"name={choice['name']}", file=gh_out)
    print("skip=false", file=gh_out)
    print(json.dumps(choice, indent=2))


def handover():
    """The pick has finished reading Telegram: start the listener again straight away (the control panel)."""
    try:
        import control
        control.Gh().dispatch("telegram-commands.yml", chain="true")
    except Exception as e:  # noqa: BLE001 - the schedule starts it anyway
        print(f"listener restart failed: {e}")


if __name__ == "__main__":
    try:
        main()
    finally:
        if os.environ.get("GITHUB_ACTIONS"):
            handover()
