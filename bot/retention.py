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
    """The read-only analytics login when it exists (ATW_ANALYTICS_* from the iPhone sign-in, analytics_connect.py;
    or YT_ANALYTICS_REFRESH_TOKEN from youtube_auth.py --analytics), else the upload login (public numbers only)."""
    if all(os.environ.get(k) for k in ("ATW_ANALYTICS_REFRESH_TOKEN", "ATW_ANALYTICS_CLIENT_ID",
                                       "ATW_ANALYTICS_CLIENT_SECRET")):    # the iPhone login (analytics_connect.py)
        cid, csec, rt = (os.environ[k].strip() for k in ("ATW_ANALYTICS_CLIENT_ID", "ATW_ANALYTICS_CLIENT_SECRET",
                                                          "ATW_ANALYTICS_REFRESH_TOKEN"))
    else:
        cid, csec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
        rt = os.environ.get("YT_ANALYTICS_REFRESH_TOKEN") or os.environ["YT_REFRESH_TOKEN"]
    _, _, t = http("https://oauth2.googleapis.com/token", {
        "client_id": cid, "client_secret": csec, "refresh_token": rt, "grant_type": "refresh_token"})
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
            metrics="views,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained", **q)
    row = (d.get("rows") or [[0] * 6])[0]
    r = dict(zip(["views", "avg_view_s", "avg_view_pct", "likes", "shares", "subs"], row))
    c = get("https://youtubeanalytics.googleapis.com/v2/reports", tok, dimensions="elapsedVideoTimeRatio",
            metrics="audienceWatchRatio,relativeRetentionPerformance", **q)
    rows = c.get("rows") or []
    r["curve"] = [(round(x, 2), round(y, 3)) for x, y, *_ in rows]
    r["relative"] = [(round(x, 2), round(z, 3)) for x, _, z in rows if z is not None] if rows and len(rows[0]) > 2 else []
    return r


def at_ratio(curve, x):
    best = min(curve, key=lambda p: abs(p[0] - x)) if curve else None
    return best[1] if best else None


def beats_timeline(name, dur):
    """[(t0, t1, beat index, text, staging summary)] for a published video: from videos/<name>/timings.json (word
    times, committed since 2026-12-08) or, for older videos, by word position."""
    p = ROOT / "videos" / name
    try:
        beats = json.loads((p / "plan.json").read_text())["beats"]
    except (OSError, ValueError, KeyError):
        return []
    counts = [len(b.get("text", "").split()) for b in beats]
    starts, k = [], 0
    for n in counts:
        starts.append(k)
        k += n
    try:
        tm = json.loads((p / "timings.json").read_text())
        times = [t[0] for t in tm["times"]]
        dur = tm.get("duration", dur)
        t0s = [times[min(i, len(times) - 1)] for i in starts]
    except (OSError, ValueError, KeyError, IndexError):
        t0s = [dur * i / max(1, k) for i in starts]
    out = []
    for i, b in enumerate(beats):
        t1 = t0s[i + 1] if i + 1 < len(beats) else dur
        shots = ", ".join(f"{x.get('size', 'medium')}/{x.get('height', 'chest')}" for x in b.get("shots") or [])
        acts = ", ".join(f"{d.get('who')}:{d.get('do')}" for d in b.get("do") or [])
        out.append((round(t0s[i], 2), round(t1, 2), i, b.get("text", ""),
                    f"set {b.get('set')}; shots {shots or 'auto'}; actions {acts or 'none'}"))
    return out


def line_at(name, ratio, dur=60.0):
    tl = beats_timeline(name, dur)
    t = ratio * (tl[-1][1] if tl else dur)
    for t0, t1, i, text, _ in tl:
        if t0 <= t < t1:
            return text
    return tl[-1][3] if tl else ""


def summarise(rec, r, dur):
    """The four numbers the user asked to push (2026-12-08): swipe-aways (hook hold: share still watching at ~3 s),
    average percentage viewed, completion (still watching at the end) and rewatches (average view over 100 %,
    or the curve above 1 = people watching parts again), plus the moments that lost the most viewers."""
    cur = r.get("curve") or []
    if not cur:
        return r
    dur = dur or 60.0
    r["duration"] = round(dur, 1)
    r["hook_hold"] = at_ratio(cur, 3 / dur)
    r["at_50pct"] = at_ratio(cur, 0.5)
    tail = [y for x, y in cur if x >= 0.9]
    r["completion"] = round(sum(tail) / len(tail), 3) if tail else at_ratio(cur, 0.97)
    r["rewatch"] = round(max(0.0, (r.get("avg_view_pct") or 0) / 100 - 1) + max(0.0, max(y for _, y in cur) - 1), 3)
    tl = beats_timeline(rec["name"], dur)
    drops = []
    for k in range(1, len(cur)):
        x0, y0 = cur[k - 1]
        x1, y1 = cur[k]
        if x1 <= 0.02 or y0 <= 0:
            continue
        lost = (y0 - y1) / y0                     # share of the remaining audience lost in this step
        t = x1 * dur
        beat = next((b for b in tl if b[0] <= t < b[1]), tl[-1] if tl else None)
        drops.append({"at_s": round(t, 1), "at_pct": round(x1 * 100), "lost_share": round(lost, 3),
                      "beat": beat[2] if beat else None, "line": beat[3] if beat else "",
                      "staging": beat[4] if beat else ""})
    if drops:                                     # rank by loss beyond the video's normal steady drain
        med = sorted(d["lost_share"] for d in drops)[len(drops) // 2]
        for d in drops:
            d["excess"] = round(d["lost_share"] - med, 3)
    seen, spots = set(), []
    for d in sorted((d for d in drops if d["at_pct"] <= 97), key=lambda d: -d["excess"]):
        if d["beat"] in seen or d["excess"] <= 0.005:
            continue
        seen.add(d["beat"])
        spots.append(d)
    r["weak_spots"] = spots[:3]
    rel = [z for _, z in r.get("relative") or []]
    if rel:
        r["vs_similar"] = round(sum(rel) / len(rel), 2)  # YouTube: 0.5 = typical for videos of this length
    return r


def score(r):
    """One ranking number for the four goals (higher = better): hook hold counts most, then % viewed,
    completion and rewatches."""
    if r.get("hook_hold") is None:
        return float(r.get("views") or 0)
    return round(40 * r["hook_hold"] + 25 * min(1.5, (r.get("avg_view_pct") or 0) / 100) +
                 20 * (r.get("completion") or 0) + 15 * min(1.0, r.get("rewatch") or 0), 2)


MIN_VIEWS = 100          # fewer views: the curve is noise, so the video is listed but not judged
MIN_AGE_DAYS = 2         # YouTube Analytics lags ~2 days


def table(rows, have_analytics):
    if have_analytics:
        h = ("| video | views | still there at 3 s (swipe-aways) | avg % viewed | completion | rewatch | "
             "vs similar videos | biggest loss (beat: line) |\n|---|---|---|---|---|---|---|---|\n")

        def f(r):
            w = (r.get("weak_spots") or [{}])[0]
            return (f"| {r['title']} | {r.get('views', 0)} | {_pct(r.get('hook_hold'))} | "
                    f"{r.get('avg_view_pct') or 0:.0f} % | {_pct(r.get('completion'))} | {_pct(r.get('rewatch'))} | "
                    f"{r.get('vs_similar', '')} | " + (f"{w['at_s']} s, beat {w['beat']}: {(w.get('line') or '')[:70]}"
                                                       if w else "no sharp drop") + " |")
    else:
        h = "| video | views | likes | comments | likes per 1k views |\n|---|---|---|---|---|\n"

        def f(r):
            return (f"| {r['title']} | {r.get('views', 0)} | {r.get('likes', 0)} | {r.get('comments', 0)} | "
                    f"{1000 * r.get('likes', 0) / max(1, r.get('views', 0)):.0f} |")
    return h + "\n".join(f(r) for r in rows)


def _pct(x):
    return "" if x is None else f"{x * 100:.0f} %"


def baseline(rows):
    keys = ("hook_hold", "avg_view_pct", "completion", "rewatch")
    out = {}
    for k in keys:
        v = [r[k] for r in rows if isinstance(r.get(k), (int, float))]
        out[k] = round(sum(v) / len(v), 3) if v else None
    return out


def weaknesses(r, base):
    """Where this video is below the channel's own average, in the user's priority order."""
    w = []
    for k, label in (("hook_hold", "swipe-aways (hook hold at 3 s)"), ("avg_view_pct", "average % viewed"),
                     ("completion", "completion"), ("rewatch", "rewatches")):
        if base.get(k) is not None and isinstance(r.get(k), (int, float)) and r[k] < base[k] * 0.95:
            w.append(f"{label}: {r[k]:.2f} vs channel {base[k]:.2f}")
    return w


def diagnosis(rows, base):
    """Per-video weak spots in words: the input for the lessons and a section of lessons.md."""
    out = []
    for r in rows:
        if not r.get("weak_spots"):
            continue
        out.append(f"### {r['title']} (videos/{r['name']}/): " + ("; ".join(r.get("weaknesses") or []) or
                                                                  "at or above the channel average"))
        for w in r["weak_spots"]:
            out.append(f"- at {w['at_s']} s it lost {w['lost_share'] * 100:.0f} % of the remaining viewers: beat "
                       f"{w['beat']} \"{w['line'][:120]}\" ({w['staging'][:160]})")
    return "\n".join(out)


def claude_lessons(rows, have_analytics, diag=""):
    """5-8 concrete lessons (Claude Code on the user's subscription: one read-only session, ~20 turns at most)."""
    ranked = [r for r in rows if r.get("views")]
    if len(ranked) < 4:
        return "- Not enough published videos with views yet to draw lessons."
    ranked.sort(key=score, reverse=True)
    best, worst = ranked[:3], ranked[-3:]
    goal = ("Goals in priority order (the user's): fewer swipe-aways (hook hold at 3 s), a higher average % viewed, "
            "more viewers reaching the end, more rewatches.")
    prompt = (
        "You analyse the real YouTube numbers of a channel of ~60-second Roblox-style story Shorts (\"In this town,"
        " ...\"). The videos start directly on the story (no title card) since 2026-12-08. " + goal +
        "\nData (best first):\n" + table(ranked, have_analytics) +
        ("\n\nWhere each video lost viewers (from the retention curve, mapped to the beat on screen):\n" + diag
         if diag else "") +
        "\n\nRead the scripts and staging of the 3 best (" + ", ".join(f"videos/{r['name']}/" for r in best) +
        ") and the 3 worst (" + ", ".join(f"videos/{r['name']}/" for r in worst) + "): script.txt and plan.json "
        "(beat 0 = the first seconds, the shots). Find what the best do that the worst don't, and what was on "
        "screen at each big loss: hook picture, premise type, escalation, explanation lines, ending, loop, camera, "
        "pacing.\n\nAnswer with 5-8 bullet points only, each a concrete, checkable rule for the NEXT script, tied "
        "to one goal, with the evidence in brackets (\"Hook: frame 0 shows the consequence at full size [the 3 "
        "best hold 80 %+ at 3 s; the worst opened on the hero walking in and held 55 %]\"). No generic advice; "
        "if the data is too thin for a claim, don't make it. Read only what you need.")
    try:
        r = subprocess.run(["claude", "-p", prompt, "--output-format", "text", "--max-turns", "20",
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
        young = (rec.get("at") or "9999")[:10] > (date.today() - timedelta(days=MIN_AGE_DAYS)).isoformat()
        r["judged"] = bool(have and not young and (r.get("views") or 0) >= MIN_VIEWS)
        rows.append(summarise(rec, r, dur) if r["judged"] else r)
    judged = [r for r in rows if r.get("judged")]
    base = baseline(judged)
    for r in judged:
        r["weaknesses"] = weaknesses(r, base)
        r["score"] = score(r)
    (HERE / "retention.json").write_text(json.dumps({"date": date.today().isoformat(), "analytics": have,
                                                     "baseline": base, "videos": rows}, indent=1, ensure_ascii=False))
    good = [r for r in rows if "error" not in r and (r.get("judged") or not have)]
    good.sort(key=score, reverse=True)
    diag = diagnosis(good, base) if have else ""
    lessons = claude_lessons(good, have, diag) if "--no-claude" not in sys.argv else "- (skipped)"
    note = "" if have else ("\n> Retention curves need the YouTube Analytics permission (yt-analytics.readonly): "
                            "connect it from the iPhone (ANALYTICS_IPHONE.md). Until then, ranked by views.\n")
    base_txt = ("\nChannel average (judged videos): " + ", ".join(f"{k} {v}" for k, v in base.items()) + "\n"
                if have and judged else "")
    md = (f"# What our real YouTube numbers say ({date.today().isoformat()})\n\nMade by bot/retention.py; read by "
          f"pick.py, write_prompt.md and the critic. Goals: fewer swipe-aways, higher % viewed, completion, "
          f"rewatches.{note}{base_txt}\n## Lessons for the next stories\n\n{lessons}\n\n"
          + (f"## Where recent videos lost viewers\n\n{diag}\n\n" if diag else "")
          + f"## The numbers (best first)\n\n{table(good, have)}\n")
    (HERE / "lessons.md").write_text(md)
    print(md)
    if tg_on:
        import tg
        msg = ["📈 Retention check" + ("" if have else " (views only: the Analytics login isn't connected yet)")]
        if have and judged:
            msg.append(f"Channel average: {_pct(base.get('hook_hold'))} still watching at 3 s, "
                       f"{base.get('avg_view_pct') or 0:.0f} % viewed, {_pct(base.get('completion'))} reach the end, "
                       f"rewatch {_pct(base.get('rewatch'))}")
        for r in good[:3]:
            msg.append(f"🏆 {r['title']}: {r.get('views', 0)} views" +
                       (f", {_pct(r.get('hook_hold'))} at 3 s, {r.get('avg_view_pct') or 0:.0f} % viewed"
                        if r.get("judged") else ""))
        if have and len(good) > 3:
            w = good[-1]
            spot = (w.get("weak_spots") or [{}])[0]
            msg.append(f"⚠️ Weakest: {w['title']}" + (f" (lost {spot['lost_share'] * 100:.0f} % at {spot['at_s']} s: "
                                                     f"\"{spot['line'][:80]}\")" if spot else ""))
        msg.append("\nLessons now used by the next videos:\n" + lessons[:1500])
        tg.send("\n".join(msg))


if __name__ == "__main__":
    main()
