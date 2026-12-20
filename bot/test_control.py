"""Offline tests for the Telegram control panel (no network, no Telegram, no GitHub):

    python3 bot/test_control.py

Every command and every button is pressed against a fake Telegram + fake GitHub and a FileStore, and the saved
state is checked after each; plus slots.py, publish.py's upload-time / visibility / draft hold, and the pick list's
buttons in tg.wait_for_reply.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
tmp = Path(tempfile.mkdtemp())
os.environ.update(ATW_STATE_FILE=str(tmp / "state.json"), TELEGRAM_CHAT_ID="42", TELEGRAM_BOT_TOKEN="x")
os.environ.pop("ELEVENLABS_API_KEY", None)
import control  # noqa: E402
import slots  # noqa: E402
import state as S  # noqa: E402
import tg as realtg  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class FakeTg:
    def __init__(self):
        self.sent, self.edits, self.videos, self.answers = [], [], [], []

    def send(self, text, buttons=None):
        self.sent.append((text, buttons))
        return len(self.sent)

    def edit(self, mid, text, buttons=None):
        self.edits.append((mid, text, buttons))
        return mid

    def answer(self, cid, text=""):
        self.answers.append(cid)

    def send_video(self, video, caption, *a, **k):
        self.videos.append((video, caption))
        return "FILEID"

    def last(self):
        return self.sent[-1][0] if self.sent else ""

    def buttons(self):
        return [d for row in (self.sent[-1][1] or []) for _, d in row] if self.sent else []


class FakeGh:
    def __init__(self, runs=None):
        self._runs = runs or {}
        self.dispatched, self.cancelled, self.reran = [], [], []

    def runs(self, wf, n=10):
        return self._runs.get(wf, [])

    def jobs(self, rid):
        return [{"name": "write", "status": "in_progress"}]

    def dispatch(self, wf, **inputs):
        self.dispatched.append((wf, inputs))

    def cancel(self, rid):
        self.cancelled.append(rid)

    def rerun_failed(self, rid):
        self.reran.append(rid)


def fresh(runs=None):
    p = Path(os.environ["ATW_STATE_FILE"])
    if p.exists():
        p.unlink()
    S._STORE = None
    t, g = FakeTg(), FakeGh(runs)
    return control.Panel(S.store(), g, t), t, g


def press(panel, data, mid=7):
    panel.handle_button({"id": "cb1", "data": data, "message": {"message_id": mid, "chat": {"id": 42}}})


# ---------------------------------------------------------------- defaults = the old behaviour
p, t, g = fresh()
s = S.settings(p.st())
ok(s["auto_publish"] and s["privacy"] == "public" and s["publish_at"] == "asap" and s["slots"] == ["08", "16"]
   and s["pick_wait"] == 60 and s["min_score"] == 0, "defaults = public, asap, 08+16, 60 min, no quality hold")

# ---------------------------------------------------------------- every command
for cmd in ["/start", "/menu", "/help", "/status", "/settings", "/drafts", "/narrator", "/analytics", "/costs"]:
    p, t, g = fresh()
    ok(p.handle_text(cmd) and t.sent and not g.dispatched, f"{cmd} answers ({t.last()[:40]!r})")
p, t, g = fresh()
p.handle_text("/menu")
ok({"status", "settings", "now", "custom", "drafts", "videos", "analytics", "costs", "narrator", "pause", "stop"}
   <= set(t.buttons()), "menu has a button for every feature")
p, t, g = fresh()
p.handle_text("/help")
ok(all(f"/{c}" in t.last() for c, _ in control.COMMANDS), "/help lists every command")
p, t, g = fresh()
p.handle_text("/narrator")
ok(S.NARRATOR in t.last() and "✅ the engine uses it" in t.last(), "/narrator shows the locked narrator, in use")
p, t, g = fresh()
p.handle_text("/pause")
ok(p.st()["paused"] and not p.st()["stopped"], "/pause saves paused")
p.handle_text("/resume")
ok(not p.st()["paused"], "/resume clears it")
p, t, g = fresh()
p.handle_text("/stop")
ok(not p.st()["stopped"] and "stop!" in t.buttons(), "/stop asks to confirm first")
p, t, g = fresh({"daily-short.yml": [{"id": 1, "status": "in_progress"}, {"id": 2, "status": "completed"}],
                 "publish-draft.yml": [{"id": 3, "status": "queued"}]})
press(p, "stop!")
ok(p.st()["stopped"] and p.st()["paused"] and g.cancelled == [1, 3], "🛑 confirm: cancels running runs + pauses")
p.handle_text("/now")
ok(not g.dispatched and "emergency stop" in t.last(), "/now refused while stopped")
p.handle_text("/resume")
ok(not p.st()["stopped"] and not p.st()["paused"], "/resume lifts the emergency stop")
p, t, g = fresh()
p.handle_text("/now")
ok(g.dispatched == [("daily-short.yml", {"idea": "", "name": "", "upload": "true", "slot": "Made now (by request)"})]
   and p.dispatched, "/now starts daily-short (5 ideas, uploads)")
p, t, g = fresh()
p.handle_text("/custom In this town, the mail comes back.")
ok(g.dispatched and g.dispatched[0][1]["idea"] == "In this town, the mail comes back.", "/custom <idea> starts it")
p, t, g = fresh()
p.handle_text("/custom")
ok(p.st()["pending"]["what"] == "custom" and not g.dispatched, "/custom alone waits for the idea")
p.handle_text("In this town, shadows file taxes.")
ok(g.dispatched and g.dispatched[0][1]["idea"] == "In this town, shadows file taxes." and not p.st().get("pending"),
   "... the next message becomes the idea")
p, t, g = fresh()
p.handle_text("/custom")
p.handle_text("/cancel")
p.handle_text("hello")
ok(not g.dispatched, "/cancel drops a waiting /custom")
p, t, g = fresh()
ok(p.handle_text("hello") is False, "plain text without a waiting /custom is not taken")
p, t, g = fresh()
p.handle_text("/nonsense")
ok("/help" in t.last(), "unknown command -> /help hint")

# ---------------------------------------------------------------- settings buttons
p, t, g = fresh()
p.handle_text("/settings")
ok({"set:auto", "set:privacy", "set:time", "set:wait", "set:score", "set:reset", "slot:08", "slot:12", "slot:16",
    "slot:20"} <= set(t.buttons()), "settings panel has every control")
press(p, "set:auto")
ok(S.settings(p.st())["auto_publish"] is False and t.edits and "OFF" in t.edits[-1][1], "auto publish toggles + panel updates in place")
press(p, "set:privacy"); a = S.settings(p.st())["privacy"]
press(p, "set:privacy"); b = S.settings(p.st())["privacy"]
press(p, "set:privacy"); c = S.settings(p.st())["privacy"]
ok([a, b, c] == ["unlisted", "private", "public"], "visibility cycles public -> unlisted -> private -> public")
press(p, "set:time")
ok(S.settings(p.st())["publish_at"] == "12:00", "upload time cycles (asap -> 12:00 ...)")
press(p, "slot:12"); press(p, "slot:20")
ok(S.settings(p.st())["slots"] == ["08", "12", "16", "20"], "videos per day: add 12:00 + 20:00 -> 4 a day")
press(p, "slot:08")
ok(S.settings(p.st())["slots"] == ["12", "16", "20"], "... remove 08:00 -> 3 a day")
press(p, "set:wait"); press(p, "set:wait"); press(p, "set:wait")
ok(S.settings(p.st())["pick_wait"] == 0, "idea wait cycles to automatic")
press(p, "set:score"); press(p, "set:score")
ok(S.settings(p.st())["min_score"] == 70, "quality bar cycles (off -> 60 -> 70)")
store2 = S.FileStore(os.environ["ATW_STATE_FILE"])
ok(S.settings(store2.load())["min_score"] == 70, "settings persist (a new process reads them back)")
press(p, "set:reset")
ok(S.settings(p.st()) == S.DEFAULT_SETTINGS, "↩️ Defaults restores the old behaviour")
ok(any("settings" in x for x in p.st()["log"]), "every change is in the audit log")
press(p, "close")
ok(t.edits[-1][1].startswith("✔️"), "✖️ Close")

# ---------------------------------------------------------------- the other buttons
for data in ["menu", "status", "now", "drafts", "pause", "resume", "narrator", "analytics", "costs", "settings",
             "custom", "stop", "anrefresh"]:
    p, t, g = fresh()
    press(p, data)
    ok(t.sent and t.answers == ["cb1"], f"button {data!r} answers")
p, t, g = fresh()
press(p, "anrefresh")
ok(g.dispatched == [("retention.yml", {"telegram": "true"})], "📈 refresh starts retention.yml")
p, t, g = fresh()
press(p, "pick:3")
ok("closed" in t.last(), "a stale idea-list button is answered")
p, t, g = fresh()
press(p, "zzz")
ok("expired" in t.last(), "unknown button -> expired")

# ---------------------------------------------------------------- status + failed production recovery
runs = {"daily-short.yml": [{"id": 9, "status": "in_progress", "display_title": "daily short (Morning)",
                             "run_started_at": "2026-12-16T08:01:00Z"},
                            {"id": 8, "status": "completed", "conclusion": "failure", "created_at": "2026-12-15T16:00:00Z",
                             "html_url": "https://x/8"}]}
p, t, g = fresh(runs)
p.handle_text("/status")
ok("In production" in t.last() and "now: write" in t.last() and "FAILED" in t.last() and "retry:8" in t.buttons(),
   "/status: live production + step, last failure + retry button")
press(p, "retry:8")
ok(g.reran == ["8"] and "Re-running" in t.last(), "🔁 retry re-runs only the failed jobs")

# ---------------------------------------------------------------- drafts
p, t, g = fresh()
p.change(lambda st: st["drafts"].update(cat_tax={"name": "cat_tax", "title": "Cat Tax", "first_line": "In this town, cats pay tax.",
                                                  "why": "automatic publishing is off", "run": "77", "status": "held",
                                                  "tg_file_id": "F1", "score": 71, "at": "2026-12-16 10:00"}), "t")
p.handle_text("/drafts")
ok("Cat Tax" in t.last() and {"dp:cat_tax", "da:cat_tax", "dr:cat_tax", "dx:cat_tax"} <= set(t.buttons()),
   "/drafts lists held videos with preview/approve/reject/redo")
press(p, "dp:cat_tax")
ok(t.videos and t.videos[-1][0] == "F1", "▶️ preview re-sends the MP4 instantly")
press(p, "da:cat_tax")
ok(g.dispatched[-1] == ("publish-draft.yml", {"name": "cat_tax", "run_id": "77"}) and
   p.st()["drafts"]["cat_tax"]["status"] == "approved", "✅ approve starts publish-draft.yml")
press(p, "da:cat_tax")
ok(len(g.dispatched) == 1 and "no longer waiting" in t.last(), "a second approve is refused (no double upload)")
p.change(lambda st: st["drafts"]["cat_tax"].update(status="held"), "t")
press(p, "dr:cat_tax")
ok(p.st()["drafts"]["cat_tax"]["status"] == "rejected", "❌ reject")
p.change(lambda st: st["drafts"]["cat_tax"].update(status="held"), "t")
press(p, "dx:cat_tax")
ok(g.dispatched[-1][0] == "daily-short.yml" and g.dispatched[-1][1]["name"] == "cat_tax_v2" and
   g.dispatched[-1][1]["idea"].startswith("In this town, cats") and p.st()["drafts"]["cat_tax"]["status"] == "redo",
   "🔁 redo re-makes it from the same idea")

# ---------------------------------------------------------------- scheduling (slots.py)
st = S.empty_state()
ok(slots.decide(st, "2026-12-16", "08")[0] and slots.decide(st, "2026-12-16", "16")[0], "08 + 16 start by default")
ok(not slots.decide(st, "2026-12-16", "07")[0] and not slots.decide(st, "2026-12-16", "12")[0], "07 / 12 don't")
st["settings"]["slots"] = ["12", "20"]
ok(slots.decide(st, "2026-12-16", "20")[0] and not slots.decide(st, "2026-12-16", "08")[0], "custom times respected")
st["slots_done"]["2026-12-16 20"] = "20:01"
ok(not slots.decide(st, "2026-12-16", "20")[0], "a slot starts at most once a day")
st["paused"] = True
ok(not slots.decide(st, "2026-12-16", "12")[0], "paused = no scheduled start")
st["paused"], st["stopped"] = False, True
ok(not slots.decide(st, "2026-12-16", "12")[0], "stopped = no scheduled start")
w = datetime(2026, 12, 16, 9, tzinfo=timezone.utc)
ok(slots.uk_hour("0 8 * * *", w) == ("2026-12-16", "08") and slots.uk_hour("0 7 * * *", w)[1] == "07",
   "winter: the 08 UTC cron is 08:00 UK, its 07 twin isn't")
su = datetime(2027, 7, 1, 9, tzinfo=timezone.utc)
ok(slots.uk_hour("0 7 * * *", su)[1] == "08" and slots.uk_hour("0 15 * * *", su)[1] == "16",
   "summer: the 07/15 UTC crons are 08/16 UK")
M = "0 7,8,11,12,15,16,19,20 * * *"          # atw-slots.yml's real cron: one line, many hours (crashed 12-17..12-20)
ok(slots.uk_hour(M, datetime(2026, 12, 20, 15, 29, tzinfo=timezone.utc)) == ("2026-12-20", "15")
   and slots.uk_hour(M, datetime(2026, 12, 20, 16, 38, tzinfo=timezone.utc)) == ("2026-12-20", "16"),
   "multi-hour cron, late start: the latest listed hour, not a crash")
ok(slots.uk_hour(M, datetime(2027, 7, 1, 7, 44, tzinfo=timezone.utc))[1] == "08"
   and slots.uk_hour(M, datetime(2026, 12, 20, 2, 0, tzinfo=timezone.utc)) == ("2026-12-19", "20"),
   "multi-hour cron: summer 07 UTC = 08 UK; after midnight = yesterday's last hour")

# ---------------------------------------------------------------- publish.py: visibility, upload time, hold
import publish  # noqa: E402
now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
ok(publish.publish_at_iso("asap", now) is None and publish.publish_at_iso("19:00", now) == "2026-12-16T19:00:00Z",
   "upload time 19:00 UK -> today 19:00Z (winter)")
ok(publish.publish_at_iso("09:00", now) == "2026-12-17T09:00:00Z", "a time already past -> tomorrow")
ok(publish.status_body("public", None) == {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
   "default upload status unchanged (public now)")
ok(publish.status_body("public", "2026-12-16T19:00:00Z")["privacyStatus"] == "private" and
   publish.status_body("public", "2026-12-16T19:00:00Z")["publishAt"], "scheduled = private + publishAt")
ok(publish.status_body("unlisted", "x") == {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False},
   "unlisted/private are never scheduled public")


def run_publish(settings=None, stopped=False, approved=False, score=80):
    p, t, g = fresh()
    p.change(lambda st: (st["settings"].update(settings or {}), st.update(stopped=stopped)), "t")
    d = Path(tempfile.mkdtemp())
    (d / "out.mp4").write_bytes(b"x")
    (d / "idea.json").write_text(json.dumps({"name": "zz_test", "first_line": "In this town, tests pass.", "title": "T"}))
    (d / "meta.json").write_text(json.dumps({"title": "T", "review": {"final": score}}))
    calls = {}
    publish.tg, publish.youtube, publish.tiktok = t, (lambda v, m, i, pr="public", w=None: calls.update(yt=(pr, w)) or ("https://yt/x", "")), (lambda v: "draft")
    publish.hold = lambda video, idea, meta, title, why: calls.update(held=why)
    used = publish.ROOT / "used_ideas.txt"
    before = used.read_text() if used.exists() else None
    import videos
    videos.deliver = lambda *a, **k: {"sent": False, "error": "test"}
    sys.argv = ["publish.py", "--video", str(d / "out.mp4"), "--idea", str(d / "idea.json"), "--meta",
                str(d / "meta.json")] + (["--approved"] if approved else [])
    try:
        publish.main()
    except SystemExit:
        pass
    finally:
        if before is not None:
            used.write_text(before)
    return calls, p


c, _ = run_publish()
ok(c.get("yt") == ("public", None) and "held" not in c, "defaults: uploads PUBLIC at once (unchanged behaviour)")
c, _ = run_publish({"privacy": "unlisted", "publish_at": "19:00"})
ok(c.get("yt", ("",))[0] == "unlisted", "visibility setting reaches the upload")
c, _ = run_publish({"publish_at": "19:00"})
ok(c.get("yt", ("", None))[1] and c["yt"][1].endswith(":00:00Z"), "upload time setting -> YouTube publishAt")
c, _ = run_publish({"auto_publish": False})
ok(c.get("held") == "automatic publishing is off" and "yt" not in c, "auto publish OFF -> held as a draft, no upload")
c, _ = run_publish({"min_score": 75}, score=70)
ok("under your bar" in (c.get("held") or "") and "yt" not in c, "critic 70 < bar 75 -> held")
c, _ = run_publish({"min_score": 75}, score=80)
ok("yt" in c, "critic 80 >= bar 75 -> uploads")
c, p2 = run_publish({"auto_publish": False}, approved=True)
ok("yt" in c and p2.st()["drafts"]["zz_test"]["status"] == "published", "an approved draft uploads + is marked published")
c, _ = run_publish(stopped=True, approved=True)
ok("held" in c and "yt" not in c, "emergency stop: nothing uploads, not even an approved draft")

# ---------------------------------------------------------------- the pick list's buttons (tg.wait_for_reply)
ups = [[{"update_id": 1, "callback_query": {"id": "a", "data": "pick:2", "message": {"chat": {"id": 42}}}}],
       [{"update_id": 2, "callback_query": {"id": "b", "data": "status", "message": {"chat": {"id": 42}}}},
        {"update_id": 3, "message": {"chat": {"id": 42}, "text": "skip"}},
        {"update_id": 4, "message": {"chat": {"id": 99}, "text": "1"}}]]
calls = []
realtg._call = lambda m, **k: (calls.append(m), ups.pop(0) if m == "getUpdates" and ups else [] if m == "getUpdates" else {})[1]
import time  # noqa: E402
other = []
got = []
for text, off in realtg.wait_for_reply(0, time.time() + 5, other.append):
    got.append(text)
    if len(got) == 2:
        break
ok(got == ["2", "skip"] and [c["data"] for c in other] == ["status"] and "answerCallbackQuery" in calls,
   "idea list: 2 tapped, other buttons go to the panel, other chats ignored")
ok(json.loads(realtg.keyboard([[("1", "pick:1")]]))["inline_keyboard"][0][0]["callback_data"] == "pick:1",
   "inline keyboard JSON")

# ---------------------------------------------------------------- pick.py with the panel (fake Claude + Telegram)
import pick  # noqa: E402


def run_pick(replies, wait=""):
    p, t, g = fresh()
    pick.tg = t
    t.skip_old_updates = lambda: 0
    t._call = lambda *a, **k: []
    seq = list(replies)

    def wfr(offset, deadline, on_button=None):
        while seq:
            x = seq.pop(0)
            if isinstance(x, dict):
                on_button(x)
                continue
            yield x, offset + 1
    t.wait_for_reply = wfr
    pick.claude_ideas = lambda combos, used: [{"name": f"idea{n}", "first_line": f"In this town, {n}.", "title": f"I{n}",
                                               "score": 20 - n} for n in range(1, 6)]
    import control as ctl
    ctl.Panel.__init__.__defaults__ = (S.store(), g, t)
    out = tmp / "idea.json"
    sys.argv = ["pick.py", "--out", str(out), "--wait-minutes", wait, "--slot", "Test"]
    os.environ["GITHUB_OUTPUT"] = str(tmp / "gh_out")
    open(tmp / "gh_out", "w").close()
    pick.main()
    ctl.Panel.__init__.__defaults__ = (None, None, None)
    return (json.loads(out.read_text()) if out.exists() and "skip=false" in open(tmp / "gh_out").read() else None), t, g, p


res, t, g, p = run_pick(["/status", {"id": "z", "data": "set:auto", "message": {"message_id": 3, "chat": {"id": 42}}}, "3"])
lst = [x for x in t.sent if "5 ideas" in x[0]]
ok(lst and {"pick:1", "pick:5", "pick:new", "pick:skip"} <= {d for row in lst[0][1] for _, d in row},
   "pick: the idea list has 1-5 / new / skip buttons")
ok(res and res["name"] == "idea3", "pick: reply 3 picks #3")
ok(any("Status" in x[0] for x in t.sent) and S.settings(p.st())["auto_publish"] is False,
   "pick: /status and settings buttons work while the list waits")
(tmp / "idea.json").unlink()
res, t, g, p = run_pick([], wait="0")
ok(res and res["name"] == "idea1" and res["picked"].startswith("automatic") and not any(x[1] for x in t.sent),
   "pick: idea wait = automatic -> top idea, no waiting")
(tmp / "idea.json").unlink()
res, t, g, p = run_pick(["/now", "skip"])
ok(res is None and g.dispatched, "pick: skip = no video; /now during a pick queues another")

# ---------------------------------------------------------------- Claude plan limit during the pick
import calendar  # noqa: E402
now = calendar.timegm((2025, 12, 16, 17, 0, 0))
ok(abs(pick.reset_wait("You've hit your 5-hour limit · resets 6:10pm (UTC)", now) - (70 * 60 + 120)) < 1,
   "limit text 'resets 6:10pm (UTC)' -> wait 70 min (+2)")
ok(pick.reset_wait("no time here", now) is None, "unreadable reset -> None")
p, t, g = fresh()
pick.tg = t
calls = {"n": 0}


def flaky(combos, used):
    calls["n"] += 1
    if calls["n"] == 1:
        raise pick.ClaudeLimit("You've hit your 5-hour limit · resets 6:10pm (UTC)")
    return ["ideas"]


pick.claude_ideas, slept = flaky, []
pick.reset_wait = lambda text, now=None: 600
pick.serve = lambda panel, sec: slept.append(sec)
ok(pick.ideas_when_ready([], []) == ["ideas"] and slept == [600] and "resets" in t.last(),
   "Claude limit: tells you, waits (answering commands), then makes the ideas")
pick.reset_wait = lambda text, now=None: 999999
calls["n"] = 0
ok(pick.ideas_when_ready([], []) is None and "won't reset in time" in t.last(), "limit too long -> skip, told")
p, t, g = fresh()
p.handle_text("/ideas")
ok(g.dispatched and g.dispatched[0][0] == "daily-short.yml", "/ideas = make one now")

print(f"\n{'ALL OK' if not FAILS else str(len(FAILS)) + ' FAILED'}")
sys.exit(1 if FAILS else 0)
