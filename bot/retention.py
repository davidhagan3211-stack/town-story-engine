"""Real YouTube retention -> lessons for the next stories (user, 2026-12-08: "Continuous improvement using actual
YouTube retention analytics ... Our primary objective is reducing swipe-away rates and increasing audience
retention").

    python bot/retention.py [--telegram] [--no-claude]

1. Every public upload (videos/*/published.json + used_ideas.txt) -> its YouTube id.
2. With the yt-analytics.readonly permission: views, average % viewed, average view duration, and the audience
   retention curve (how many are still watching at 3 s, 10 s, 25 %, 50 %, the end), plus where the biggest drop
   is, mapped to the script line spoken there. Without it (the login only has upload/readonly): public views,
   likes and comments from the Data API, and the report says which permission is missing.
3. bot/retention.json (the numbers) and bot/lessons.md: a data table, then 5-8 concrete lessons that Claude Code
   (the user's subscription, no paid API) draws by comparing the best and worst videos' scripts and plans.
   pick.py and write_prompt.md / critic.md read lessons.md, so every new idea and script learns from them.
Never prints tokens. Read-only on YouTube.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from publish import http  # noqa: E402
from videos import published_records  # noqa: E402

ANALYTICS = "https://www.googleapis.com/auth/yt-analytics.readonly"


def token():
    _, _, t = http("https://oauth2.googleapis.com/token", {
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    _, _, info = http("https://oauth2.googleapis.com/tokeninfo?access_token=" + t["access_token"])
    return t["access_token"], set((info.get("scope") or "").split())


def vid(url):
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", url or "")
    return m[1] if m else None


def get(url, tok, **q):
    _, _, d = http(url + "?" + urllib.parse.urlencode(q), headers={"Authorization": f"Bearer {tok}"})
    return d


def data_stats(tok, ids):
    out = {}
    for i in range(0, len(ids), 50):
        d = get("https://www.googleapis.com/youtube/v3/videos", tok, part="statistics,contentDetails",
                id=",".join(ids[i:i + 50]))
        for it in d.get("items", []):
            s = it.get("statistics", {})
            out[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                             "comments": int(s.get("commentCount", 0))}
    return out


def analytics(tok, v, since):
    q = dict(ids="channel==MINE", startDate=since, endDate=date.today().isoformat(), filters=f"video=={v}")
    d = get("https://youtubeanalytics.googleapis.com/v2/reports", tok,
            metrics="views,averageViewDuration,averageViewPercentage,likes,subscribersGained", **q)
    row = (d.get("rows") or [[0, 0, 0, 0, 0]])[0]
    r = dict(zip(["views", "avg_view_s", "avg_view_pct", "likes", "subs"], row))
    c = get("https://youtubeanalytics.googleapis.com/v2/reports", tok, dimensions="elapsedVideoTimeRatio",
            metrics="audienceWatchRatio", **q)
    r["curve"] = [(round(x, 2), round(y, 3)) for x, y in c.get("rows") or []]
    return r


def at_ratio(curve, x):
    best = min(curve, key=lambda p: abs(p[0] - x)) if curve else None
    return best[1] if best else None


def line_at(name, ratio):
    """The script sentence spoken at this point of the video (by word position: a close enough map)."""
    p = ROOT / "videos" / name / "plan.json"
    try:
        beats = [b["text"] for b in json.loads(p.read_text())["beats"]]
    except (OSError, ValueError, KeyError):
        return ""
    words = [len(b.split()) for b in beats]
    goal, run = ratio * sum(words), 0
    for b, n in zip(beats, words):
        run += n
        if run >= goal:
            return b
    return beats[-1] if beats else ""


def summarise(rec, r, dur):
    cur = r.get("curve") or []
    if cur:
        r["at_3s"] = at_ratio(cur, 3 / dur) if dur else None
        r["at_50pct"] = at_ratio(cur, 0.5)
        r["at_end"] = at_ratio(cur, 0.97)
        drops = [(cur[k][0], cur[k - 1][1] - cur[k][1]) for k in range(1, len(cur)) if cur[k][0] > 0.04]
        if drops:
            x, d = max(drops, key=lambda p: p[1])
            r["biggest_drop"] = {"at_pct": round(x * 100), "lost": round(d, 3), "line": line_at(rec["name"], x)}
    return r


def table(rows, have_analytics):
    if have_analytics:
        h = "| video | views | avg % viewed | still there at 3 s | at 50 % | at end | biggest drop (line) |\n|---|---|---|---|---|---|---|\n"
        f = lambda r: (f"| {r['title']} | {r.get('views', 0)} | {r.get('avg_view_pct', 0):.0f} % | "  # noqa: E731
                       f"{_pct(r.get('at_3s'))} | {_pct(r.get('at_50pct'))} | {_pct(r.get('at_end'))} | "
                       f"{(r.get('biggest_drop') or {}).get('at_pct', '')} %: {(r.get('biggest_drop') or {}).get('line', '')[:80]} |")
    else:
        h = "| video | views | likes | comments | likes per 1k views |\n|---|---|---|---|---|\n"
        f = lambda r: (f"| {r['title']} | {r.get('views', 0)} | {r.get('likes', 0)} | {r.get('comments', 0)} | "  # noqa: E731
                       f"{1000 * r.get('likes', 0) / max(1, r.get('views', 0)):.0f} |")
    return h + "\n".join(f(r) for r in rows)


def _pct(x):
    return "" if x is None else f"{x * 100:.0f} %"


def claude_lessons(rows, have_analytics):
    """5-8 concrete lessons from the best vs the worst videos (Claude Code on the user's subscription)."""
    ranked = [r for r in rows if r.get("views")]
    if len(ranked) < 4:
        return "- Not enough published videos with views yet to draw lessons."
    key = (lambda r: r.get("avg_view_pct") or 0) if have_analytics else (lambda r: r.get("views") or 0)
    ranked.sort(key=key, reverse=True)
    best, worst = ranked[:3], ranked[-3:]
    prompt = (
        "You analyse the real YouTube numbers of a channel of 60-second Roblox-style story Shorts (\"In this town,"
        " ...\"). Goal: fewer swipe-aways, higher retention. Data (best first):\n" + table(ranked, have_analytics) +
        "\n\nRead the scripts and staging of the 3 best (" + ", ".join(f"videos/{r['name']}/" for r in best) +
        ") and the 3 worst (" + ", ".join(f"videos/{r['name']}/" for r in worst) + "): script.txt, plan.json "
        "(beat 1 = the first 2 seconds, the shots, the cover text). Find what the best do that the worst don't: "
        "hook picture, premise type, escalation, ending, camera, pacing, title/cover. Where the curve shows the "
        "biggest drop, say what was on screen and in the line there.\n\nAnswer with 5-8 bullet points only, each "
        "a concrete, actionable rule for the NEXT script (\"Open on the consequence at full size: the 3 best all "
        "start mid-disaster; the worst start with the hero walking in\"), with the evidence in brackets. No "
        "generic advice. If the data is too thin for a claim, don't make it.")
    try:
        r = subprocess.run(["claude", "-p", prompt, "--output-format", "text", "--max-turns", "30",
                            "--allowedTools", "Read,Glob,Grep"], capture_output=True, text=True, timeout=1200)
        out = r.stdout.strip()
        return out if out.startswith(("-", "*", "•")) or "\n-" in out else "- (no lessons: " + out[-200:] + ")"
    except Exception as e:                       # noqa: BLE001
        return f"- (lessons could not be drawn: {type(e).__name__})"


def main():
    tg_on = "--telegram" in sys.argv
    recs = [r for r in published_records() if vid(r.get("youtube"))]
    if not recs:
        print("no published videos")
        return
    tok, scopes = token()
    have = ANALYTICS in scopes
    print("YouTube permissions:", " ".join(s.rsplit("/", 1)[-1] for s in sorted(scopes)))
    since = min((r.get("at") or "2026-11-30")[:10] for r in recs)
    since = min(since, (date.today() - timedelta(days=1)).isoformat())
    rows = []
    stats = {} if have else data_stats(tok, [vid(r["youtube"]) for r in recs])
    for rec in recs:
        v = vid(rec["youtube"])
        try:
            r = analytics(tok, v, since) if have else dict(stats.get(v, {}))
        except RuntimeError as e:
            r = {"error": str(e)[:200]}
        r.update(name=rec["name"], title=rec.get("title") or rec["name"], youtube=rec["youtube"],
                 at=rec.get("at", ""))
        dur = rec.get("duration") or ((r.get("avg_view_s") or 0) / (r["avg_view_pct"] / 100)
                                      if r.get("avg_view_pct") else 0)
        rows.append(summarise(rec, r, dur) if have else r)
    (HERE / "retention.json").write_text(json.dumps({"date": date.today().isoformat(), "analytics": have,
                                                     "videos": rows}, indent=1, ensure_ascii=False))
    good = [r for r in rows if "error" not in r]
    good.sort(key=(lambda r: r.get("avg_view_pct") or 0) if have else (lambda r: r.get("views") or 0), reverse=True)
    lessons = claude_lessons(good, have) if "--no-claude" not in sys.argv else "- (skipped)"
    note = "" if have else ("\n> Retention curves need the YouTube Analytics permission (yt-analytics.readonly), which "
                            "this login doesn't have: ranked by views until it is added.\n")
    md = (f"# What our real YouTube numbers say ({date.today().isoformat()})\n\nMade by bot/retention.py; read by "
          f"pick.py, write_prompt.md and critic.md.{note}\n## Lessons for the next stories\n\n{lessons}\n\n"
          f"## The numbers (best first)\n\n{table(good, have)}\n")
    (HERE / "lessons.md").write_text(md)
    print(md)
    if tg_on:
        import tg
        top = good[:3]
        msg = ["📈 Weekly retention check" + ("" if have else " (views only: no Analytics permission)")]
        for r in top:
            msg.append(f"• {r['title']}: {r.get('views', 0)} views" +
                       (f", {r.get('avg_view_pct', 0):.0f} % watched" if have else ""))
        msg.append("\nLessons for the next videos:\n" + lessons[:1500])
        tg.send("\n".join(msg))


if __name__ == "__main__":
    main()
