"""Real YouTube retention -> lessons for the next stories (user, 2026-12-08: "Continuous improvement using actual
YouTube retention analytics ... Our primary objective is reducing swipe-away rates and increasing audience
retention").

    python bot/retention.py [--telegram] [--no-claude]

1. Every public upload (videos/*/published.json + used_ideas.txt) -> its YouTube id.
2. With the yt-analytics.readonly permission: views, average % viewed, average view duration, and the audience
   retention curve (how many are still watching at 3 s, 10 s, 25 %, 50 %, the end), plus where the biggest drop
   is, mapped to the script line spoken there. Without it (the login only has upload/readonly): public views,
   likes and comments from the Data API, and the report says which permission is missing.
3. bot/retention.json (the numbers) and bot/lessons.md, both built by CODE (user, 2026-12-08: deterministic, no AI
   pass): the user's standing directives, the reference videos, each new video vs the frozen baseline
   (bot/retention_baseline.json), where videos lost viewers, and the table. pick.py, write_prompt.md and critic.md
   read lessons.md. `--claude` adds the old Claude-drawn hypotheses (manual runs only; never a permanent rule).

What the numbers mean (verified on our own data, 2026-12-08). YouTube's audienceWatchRatio counts every play of
each moment, loops and replays included, so on Shorts it starts ABOVE 1 (1.25-1.6 at 1 %): it is not "share of
viewers still there" and says nothing about swipe-aways.
- watch_3s: audienceWatchRatio at 3 s (replays included). NOT 3-second retention, NOT the swipe-away rate.
- swipe-away: Studio's "viewed vs swiped away" has no documented Analytics API metric. The closest the API gives is
  engagedViews / views: `engaged_share` (confirmed available 2026-12-08). It is NOT stayed-to-watch: views count
  every loop, so looping videos score LOWER (Complaint Elves, the best-retained, had the lowest share, 36 %).
  Reported for reference only, never ranked.
- avg_view_pct: YouTube's averageViewPercentage (exact, as reported).
- completion: mean audienceWatchRatio over the last 10 % of the video (approximately the share reaching the end;
  a viewer on a second loop can add to it).
- rewatch_est: ESTIMATE, YouTube reports no rewatch metric: (audienceWatchRatio at the very start - 1) = extra
  plays of the opening per view, i.e. loops/replays, plus any averageViewPercentage above 100 %.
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
    try:                                          # the API's closest thing to "stayed to watch" (probe each run)
        e = get("https://youtubeanalytics.googleapis.com/v2/reports", tok, metrics="views,engagedViews", **q)
        ev = (e.get("rows") or [[0, 0]])[0]
        r["engaged_views"] = ev[1]
        r["engaged_share"] = round(ev[1] / ev[0], 3) if ev[0] else None
    except RuntimeError as ex:
        r["engaged_views"] = r["engaged_share"] = None
        r["engaged_error"] = str(ex)[:160]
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
    """watch_3s, completion and rewatch_est from the curve (definitions in the module docstring), plus the moments
    that lost the most viewers."""
    cur = r.get("curve") or []
    if not cur:
        return r
    dur = dur or 60.0
    r["duration"] = round(dur, 1)
    r["watch_3s"] = at_ratio(cur, 3 / dur)
    r["at_50pct"] = at_ratio(cur, 0.5)
    tail = [y for x, y in cur if x >= 0.9]
    r["completion"] = round(sum(tail) / len(tail), 3) if tail else at_ratio(cur, 0.97)
    r["rewatch_est"] = round(max(0.0, (r.get("avg_view_pct") or 0) / 100 - 1) + max(0.0, cur[0][1] - 1), 3)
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
    """One ranking number (higher = better), from the exact or near-exact numbers: % viewed and completion (the
    user's baseline metrics), the rewatch estimate least. watch_3s and engaged_share are not used: replays inflate
    the first and deflate the second (2026-12-08 data: the most-looped video had the lowest engaged share)."""
    if r.get("completion") is None:
        return float(r.get("views") or 0)
    return round(50 * min(1.5, (r.get("avg_view_pct") or 0) / 100) + 40 * r["completion"] +
                 10 * min(1.0, r.get("rewatch_est") or 0), 2)


MIN_VIEWS = 100          # fewer views: the curve is noise, so the video is listed but not judged
MIN_AGE_DAYS = 2         # YouTube Analytics lags ~2 days


def table(rows, have_analytics):
    if have_analytics:
        h = ("| video | views | avg % viewed | completion | engaged share (loops lower it; not swipe-away) | "
             "watch ratio at 3 s (incl. replays) | rewatch (estimate) | vs similar videos | biggest loss (beat: line) |"
             "\n|---|---|---|---|---|---|---|---|---|\n")

        def f(r):
            w = (r.get("weak_spots") or [{}])[0]
            return (f"| {r['title']} | {r.get('views', 0)} | {r.get('avg_view_pct') or 0:.0f} % | "
                    f"{_pct(r.get('completion'))} | {_pct(r.get('engaged_share')) or 'n/a'} | "
                    f"{_x(r.get('watch_3s'))} | {_x(r.get('rewatch_est'))} | "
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


def _x(x):
    return "" if x is None else f"{x:.2f}"


def baseline(rows):
    keys = ("avg_view_pct", "completion", "engaged_share", "watch_3s", "rewatch_est")
    out = {}
    for k in keys:
        v = [r[k] for r in rows if isinstance(r.get(k), (int, float))]
        out[k] = round(sum(v) / len(v), 3) if v else None
    return out


def weaknesses(r, base):
    """Where this video is below the channel's own average, in the user's priority order."""
    w = []
    for k, label in (("avg_view_pct", "average % viewed"), ("completion", "completion"),
                     ("rewatch_est", "rewatch (estimate)")):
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


# The user's standing directives (2026-12-08). Written into lessons.md by code on every run, so the picker, writer
# and critic always get them; they change only when the user changes them.
DIRECTIVES = """User's directives (2026-12-08), apply to every new story:
- No unnecessary character introductions: a character appears doing something, never presented ("This is Max...").
- Immediate physical consequences: the rule's effect is on screen, big, in the first seconds and after every trigger.
- No narrated stillness: never a beat where the narrator explains while nobody on screen moves or anything changes.
- Increasingly entertaining events throughout: each event bigger or funnier than the one before, to the last second.
User's directives (2026-12-09, from the Height Thief review), keep every earlier improvement:
- Say the premise ONCE in the opening: one clear, consistent rule, stated immediately and never re-explained.
- Frame the action: no compositions that are mostly empty sky or empty ground; low and high shots still fill the
  frame with characters, props or set.
- Raise emotional stakes and urgency all the way through: what the hero stands to lose, and a clock or a threat.
- End on a stronger comedic twist, set up earlier in the story.
- Connect the ending to the opening (the last line or picture leads back into the first) so the video loops."""

HYPOTHESES = """### Predictions under test (frame reviews, NOT measured viewer behaviour)
- 2026-12-09 Height Thief (bragging_height_swap) scored 7.4/10 PREDICTED: better physical comedy, camera, captions,
  reactions and set interaction; weak points: premise explained twice, empty sky/ground, low stakes, weak final
  twist, no loop. Test: its avg % viewed and completion vs the baseline once judged, then the next 3+ videos made
  with the 2026-12-09 directives vs the baseline; loop/twist via the rewatch estimate. Never cite as a result."""


METRIC_NOTE = ("Exact from YouTube: views, avg % viewed. Derived from the retention curve (audienceWatchRatio, which "
               "counts replays, so it starts above 100 % on Shorts): completion ~ share reaching the end; watch ratio "
               "at 3 s is NOT the swipe-away rate. Engaged share = engagedViews / views: NOT Studio's "
               "stayed-to-watch (that has no API metric); loops lower it, so it is shown for reference only. Rewatch = an ESTIMATE (opening plays "
               "above 1 per view); YouTube reports no rewatch metric.")

MIN_EVIDENCE = 3          # a pattern must hold in at least this many judged videos ...
MIN_JUDGED = 12           # ... and the channel needs this many judged videos before ANY permanent rule


def evidence_status(judged):
    return ("### When a pattern may become a permanent rule\n\n"
            f"Judged videos so far: {len(judged)} (>= {MIN_VIEWS} views, >= {MIN_AGE_DAYS} days old). A pattern seen "
            f"here becomes a permanent creative rule only when it holds in >= {MIN_EVIDENCE} judged videos in the same "
            f"direction, in two retention reports, with >= {MIN_JUDGED} judged videos on the channel, and the user "
            "agrees. Until then it is a hypothesis: use it, but never as a rule.")


def references(rows, fixed):
    """The reference videos with their real numbers and opening lines (from plan.json), built by code."""
    by = {r["name"]: r for r in rows}
    out = ["### High-retention references (user, 2026-12-08): study their openings and escalation"]
    for n in fixed.get("references", []):
        r = by.get(n, {})
        try:
            beats = json.loads((ROOT / "videos" / n / "plan.json").read_text())["beats"]
        except (OSError, ValueError, KeyError):
            beats = []
        first = " / ".join(b.get("text", "") for b in beats[:2])[:220]
        out.append(f"- {r.get('title', n)} (videos/{n}/): {r.get('avg_view_pct') or 0:.0f} % viewed, "
                   f"{_pct(r.get('completion')) or '?'} completion. Opens: \"{first}\"")
    return "\n".join(out)


def vs_baseline(rows, fixed):
    """Every video published after the frozen baseline, against it (percentage points)."""
    out = []
    for r in sorted(rows, key=lambda r: r.get("at", "")):
        if r["name"] in fixed["videos"] or (r.get("at") or "")[:10] < fixed["compare_from"]:
            continue
        if not r.get("judged"):
            out.append(f"- {r['title']}: waiting for data ({r.get('views') or 0} views; judged at >= {MIN_VIEWS} views "
                       f"and {MIN_AGE_DAYS} days old)")
            continue
        dv = (r.get("avg_view_pct") or 0) - fixed["avg_view_pct"]
        dc = ((r.get("completion") or 0) - fixed["completion"]) * 100
        tag = "✅ above" if dv >= 0 and dc >= 0 else "❌ below" if dv < 0 and dc < 0 else "➖ mixed"
        out.append(f"- {r['title']}: {tag}: {r.get('avg_view_pct') or 0:.0f} % viewed ({dv:+.0f} pts), "
                   f"{(r.get('completion') or 0) * 100:.0f} % completion ({dc:+.0f} pts)")
    return "\n".join(out) or "- No video published after the baseline has been judged yet."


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
    fixed = json.loads((HERE / "retention_baseline.json").read_text())
    vs = vs_baseline(rows, fixed)
    hyp = claude_lessons(good, have, diag) if "--claude" in sys.argv else ""
    note = "" if have else ("\n> Retention curves need the YouTube Analytics permission (yt-analytics.readonly): "
                            "connect it from the iPhone (ANALYTICS_IPHONE.md). Until then, ranked by views.\n")
    md = (f"# What our real YouTube numbers say ({date.today().isoformat()})\n\nBuilt by code (bot/retention.py, no AI "
          f"pass); read by pick.py, write_prompt.md and the critic. Goals: fewer swipe-aways, higher % viewed, "
          f"completion, rewatches.{note}\n## Lessons for the next stories\n\n{DIRECTIVES}\n\n"
          f"{references(rows, fixed)}\n\n{HYPOTHESES}\n\n{evidence_status(judged)}\n\n## New videos vs the baseline "
          f"({fixed['avg_view_pct']:.0f} % viewed, {fixed['completion'] * 100:.0f} % completion; "
          f"set {fixed['set_on']})\n\n{vs}\n\n"
          + (f"## Hypotheses drawn by Claude (manual --claude run; NOT rules)\n\n{hyp}\n\n" if hyp else "")
          + (f"## Where recent videos lost viewers\n\n{diag}\n\n" if diag else "")
          + f"## The numbers (best first)\n\n{METRIC_NOTE}\n\n{table(good, have)}\n")
    (HERE / "lessons.md").write_text(md)
    print(md)
    if tg_on:
        import tg
        msg = ["📈 Retention check" + ("" if have else " (views only: the Analytics login isn't connected yet)")]
        if have and judged:
            es = base.get("engaged_share")
            msg.append(f"Channel average ({len(judged)} videos): {base.get('avg_view_pct') or 0:.0f} % viewed, "
                       f"{_pct(base.get('completion'))} completion, rewatch estimate {_x(base.get('rewatch_est'))}. "
                       f"Swiped-away vs stayed: not in the YouTube API (Studio only); engaged share "
                       f"{_pct(es) if es is not None else 'n/a'} is not a substitute, "
                       f"loops lower it")
        msg.append(f"\nNew videos vs the baseline ({fixed['avg_view_pct']:.0f} % viewed / "
                   f"{fixed['completion'] * 100:.0f} % completion):\n{vs}")
        for r in good[:3]:
            msg.append(f"🏆 {r['title']}: {r.get('views', 0)} views" +
                       (f", {r.get('avg_view_pct') or 0:.0f} % viewed, {_pct(r.get('completion'))} completion"
                        if r.get("judged") else ""))
        if have and len(good) > 3:
            w = good[-1]
            spot = (w.get("weak_spots") or [{}])[0]
            msg.append(f"⚠️ Weakest: {w['title']}" + (f" (lost {spot['lost_share'] * 100:.0f} % at {spot['at_s']} s: "
                                                     f"\"{spot['line'][:80]}\")" if spot else ""))
        msg.append("\n" + evidence_status(judged).split("\n", 2)[-1][:600])
        tg.send("\n".join(msg)[:4000])

if __name__ == "__main__":
    main()
