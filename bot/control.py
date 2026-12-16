"""And Then What control panel on Telegram: commands + interactive buttons (owner, 2026-12-16: "functional parity
with Canusurvivebot"). The features mirror the Stick Happens studio bot, rebuilt here for this repo: nothing is
shared with it (own Telegram bot, own state branch `atw-state`, own workflows), so a setting changed in one bot can
never affect the other.

    /menu      every control as buttons            /status    productions, schedule, drafts, failures (+ retry)
    /settings  auto publish, privacy, upload time, videos per day + times, idea wait, quality bar
    /now       make a video now (5 ideas)          /custom <idea>   make your own idea now
    /drafts    held videos: preview / approve / reject / redo
    /pause /resume   scheduled productions          /stop      emergency stop (cancels what is running)
    /narrator  the locked narrator                 /analytics retention numbers    /costs  usage + credits
    /videos    recent videos as MP4 (bot/videos.py, unchanged)

Used by bot/listen.py (between productions) and bot/pick.py (while the idea list waits), so commands always work.
Everything outside Telegram goes through `Gh` (GitHub API via the gh CLI) so tests can swap it.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import state as S  # noqa: E402
import tg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "davidhagan3211-stack/town-story-engine")
PRIVACY = ["public", "unlisted", "private"]
PUBLISH_AT = ["asap", "12:00", "17:00", "19:00"]
PICK_WAIT = [60, 30, 90, 0]
MIN_SCORE = [0, 60, 70, 75, 80]
COMMANDS = [("menu", "All controls as buttons"), ("status", "Productions, schedule, drafts, failures"),
            ("settings", "Publishing, schedule, quality"), ("now", "Make a video now"),
            ("custom", "Make your own idea: /custom In this town, ..."), ("drafts", "Held videos: approve/reject"),
            ("pause", "Pause scheduled productions"), ("resume", "Resume"), ("stop", "Emergency stop"),
            ("narrator", "Narrator settings"), ("analytics", "Retention analytics"), ("costs", "Usage and costs"),
            ("videos", "Your recent videos (MP4)")]


def uk_now():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/London"))
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc)


class Gh:
    """The few GitHub calls the panel needs (gh CLI, the job's GITHUB_TOKEN; never printed)."""

    def _api(self, path, *args):
        r = subprocess.run(["gh", "api", f"repos/{REPO}/{path}", *args], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"GitHub {path.split('?')[0]}: {(r.stderr or r.stdout).strip()[:160]}")
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def runs(self, workflow, n=10):
        return self._api(f"actions/workflows/{workflow}/runs?per_page={n}").get("workflow_runs", [])

    def jobs(self, run_id):
        return self._api(f"actions/runs/{run_id}/jobs").get("jobs", [])

    def dispatch(self, workflow, **inputs):
        args = ["-X", "POST", "-f", "ref=main"]
        for k, v in inputs.items():
            args += ["-f", f"inputs[{k}]={v}"]
        self._api(f"actions/workflows/{workflow}/dispatches", *args)

    def cancel(self, run_id):
        self._api(f"actions/runs/{run_id}/cancel", "-X", "POST")

    def rerun_failed(self, run_id):
        self._api(f"actions/runs/{run_id}/rerun-failed-jobs", "-X", "POST")


class Panel:
    def __init__(self, store=None, gh=None, telegram=None):
        self.store = store or S.store()
        self.gh = gh or Gh()
        self.tg = telegram or tg
        self.dispatched = False        # the listener steps aside after starting a production (its pick reads Telegram)

    # ------------------------------------------------------------------ small helpers
    def st(self):
        return self.store.load()

    def change(self, fn, msg):
        return self.store.transact(fn, msg)

    def active_runs(self):
        try:
            return [r for r in self.gh.runs("daily-short.yml") if r.get("status") != "completed"]
        except Exception as e:  # noqa: BLE001
            print(e)
            return []

    def next_slot(self, st):
        s = S.settings(st)
        if st.get("paused") or not s["slots"]:
            return None
        now = uk_now()
        for day in (0, 1):
            for h in sorted(s["slots"]):
                t = (now + timedelta(days=day)).replace(hour=int(h), minute=0, second=0, microsecond=0)
                if t > now:
                    return t
        return None

    # ------------------------------------------------------------------ views
    def menu(self):
        st = self.st()
        state = "🛑 STOPPED" if st.get("stopped") else "⏸ paused" if st.get("paused") else "▶️ running"
        self.tg.send(f"🎛 Control panel ({state})\nTap a button, or send /help for the commands.", [
            [("📊 Status", "status"), ("⚙️ Settings", "settings")],
            [("🎬 Make one now", "now"), ("✍️ My own idea", "custom")],
            [("🗂 Drafts", "drafts"), ("📼 Videos", "videos")],
            [("📈 Analytics", "analytics"), ("💷 Usage & costs", "costs")],
            [("🎙 Narrator", "narrator")],
            [("▶️ Resume", "resume") if st.get("paused") else ("⏸ Pause", "pause"), ("🛑 Emergency stop", "stop")]])

    def help(self):
        self.tg.send("Commands:\n" + "\n".join(f"/{c} - {d}" for c, d in COMMANDS) +
                     "\n\nYour own idea: /custom In this town, ... (or tap ✍️ and send it).")

    def settings_text(self, st):
        s = S.settings(st)
        slots = ", ".join(f"{h}:00" for h in sorted(s["slots"])) or "none"
        return ("⚙️ Settings (saved on the atw-state branch; this bot only)\n\n"
                f"🤖 Automatic publishing: {'ON: uploads by itself' if s['auto_publish'] else 'OFF: every video waits in /drafts'}\n"
                f"👁 YouTube visibility: {s['privacy'].upper()}\n"
                f"🕒 Upload time: {'as soon as it is ready' if s['publish_at'] == 'asap' else s['publish_at'] + ' UK (YouTube schedules it)'}\n"
                f"📅 Videos per day: {len(s['slots'])} (starts {slots} UK)\n"
                f"⏳ Idea choice: {'automatic (top idea)' if not s['pick_wait'] else str(s['pick_wait']) + ' min to reply'}\n"
                f"🧐 Quality bar: {'off' if not s['min_score'] else str(s['min_score']) + '/100 critic score, below = held as a draft'}\n"
                f"🎙 Narrator: {S.NARRATOR} (locked)")

    def settings_buttons(self, st):
        s = S.settings(st)
        return [[(f"🤖 Auto publish: {'ON' if s['auto_publish'] else 'OFF'}", "set:auto")],
                [(f"👁 {s['privacy']}", "set:privacy"), (f"🕒 {s['publish_at']}", "set:time")],
                [(("✅ " if h in s["slots"] else "▫️ ") + f"{h}:00", f"slot:{h}") for h in S.SLOT_CHOICES],
                [(f"⏳ Idea wait: {s['pick_wait'] or 'auto'}", "set:wait"),
                 (f"🧐 Bar: {s['min_score'] or 'off'}", "set:score")],
                [("↩️ Defaults", "set:reset"), ("✖️ Close", "close")]]

    def settings(self, message_id=None):
        st = self.st()
        if message_id:
            self.tg.edit(message_id, self.settings_text(st), self.settings_buttons(st))
        else:
            self.tg.send(self.settings_text(st), self.settings_buttons(st))

    def set(self, what, message_id=None):
        def fn(st):
            s = st["settings"]

            def cycle(key, opts):
                s[key] = opts[(opts.index(s[key]) + 1) % len(opts)] if s[key] in opts else opts[0]

            if what == "auto":
                s["auto_publish"] = not s["auto_publish"]
            elif what == "privacy":
                cycle("privacy", PRIVACY)
            elif what == "time":
                cycle("publish_at", PUBLISH_AT)
            elif what == "wait":
                cycle("pick_wait", PICK_WAIT)
            elif what == "score":
                cycle("min_score", MIN_SCORE)
            elif what == "reset":
                st["settings"] = dict(S.DEFAULT_SETTINGS)
            elif what.startswith("slot:"):
                h = what[5:]
                if h in S.SLOT_CHOICES:
                    s["slots"] = sorted(set(s["slots"]) ^ {h})
            S.note(st, f"settings {what} -> {json.dumps(st['settings'])}")
        self.change(fn, f"settings: {what}")
        self.settings(message_id)

    def status(self):
        st = self.st()
        s = S.settings(st)
        lines = ["📊 Status"]
        lines.append("🛑 EMERGENCY STOP is on: nothing runs until /resume." if st.get("stopped") else
                     "⏸ Scheduled productions are PAUSED (/resume)." if st.get("paused") else
                     "▶️ Scheduled productions are ON.")
        nxt = self.next_slot(st)
        lines.append(f"📅 Next scheduled start: {nxt:%a %H:%M} UK" if nxt else "📅 No scheduled start.")
        lines.append(f"🤖 Auto publish {'ON' if s['auto_publish'] else 'OFF'} · {s['privacy']} · "
                     f"{len(s['slots'])} a day")
        buttons = []
        try:
            runs = self.gh.runs("daily-short.yml", 10)
        except Exception as e:  # noqa: BLE001
            runs = []
            lines.append(f"⚠️ Couldn't read GitHub: {e}")
        live = [r for r in runs if r.get("status") != "completed"]
        for r in live:
            step = ""
            try:
                cur = [j for j in self.gh.jobs(r["id"]) if j.get("status") == "in_progress"]
                step = f", now: {cur[0]['name']}" if cur else ""
            except Exception:  # noqa: BLE001
                pass
            lines.append(f"🎬 In production: {r.get('display_title') or 'video'} "
                         f"({r['status']}, started {r.get('run_started_at', '')[11:16]} UTC{step})")
        if not live:
            lines.append("🎬 Nothing in production right now.")
        done = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") not in ("skipped",)]
        last = done[0] if done else None
        if last and last.get("conclusion") == "failure":
            lines.append(f"❌ The last production FAILED ({last.get('created_at', '')[:16].replace('T', ' ')} UTC): "
                         f"{last.get('html_url', '')}")
            buttons.append([("🔁 Retry the failed part", f"retry:{last['id']}")])
        elif last:
            lines.append(f"✅ Last production: {last.get('conclusion')} ({last.get('created_at', '')[:16].replace('T', ' ')} UTC)")
        held = [d for d in st.get("drafts", {}).values() if d.get("status") == "held"]
        lines.append(f"🗂 Drafts waiting: {len(held)}" + (" (/drafts)" if held else ""))
        try:
            import videos
            pub = videos.published_records()
            if pub:
                lines.append(f"▶️ Last published: {pub[0]['title'][:50]} ({pub[0].get('at', '')}) {pub[0].get('youtube', '')}")
        except Exception as e:  # noqa: BLE001
            print(e)
        buttons.append([("▶️ Resume", "resume") if st.get("paused") else ("⏸ Pause", "pause"),
                        ("🛑 Emergency stop", "stop")])
        buttons.append([("🔄 Refresh", "status"), ("🎛 Menu", "menu")])
        self.tg.send("\n".join(lines), buttons)

    # ------------------------------------------------------------------ actions
    def pause(self):
        self.change(lambda st: (st.update(paused=True), S.note(st, "paused")), "pause")
        self.tg.send("⏸ Paused: no scheduled productions until /resume. A video already in production finishes "
                     "normally (/stop cancels it). /now still works.", [[("▶️ Resume", "resume")]])

    def resume(self):
        self.change(lambda st: (st.update(paused=False, stopped=False), S.note(st, "resumed")), "resume")
        nxt = self.next_slot(self.st())
        self.tg.send("▶️ Resumed." + (f" Next scheduled start: {nxt:%a %H:%M} UK." if nxt else
                                     " (No start times are set: /settings.)"))

    def stop_ask(self):
        self.tg.send("🛑 Emergency stop: cancel every production that is running or queued AND pause the "
                     "schedule?", [[("🛑 Yes, stop everything", "stop!"), ("✖️ No", "close")]])

    def stop(self):
        self.change(lambda st: (st.update(paused=True, stopped=True), S.note(st, "EMERGENCY STOP")), "stop")
        n, errs = 0, []
        for wf in ("daily-short.yml", "publish-draft.yml"):
            try:
                for r in self.gh.runs(wf, 10):
                    if r.get("status") != "completed":
                        self.gh.cancel(r["id"])
                        n += 1
            except Exception as e:  # noqa: BLE001
                errs.append(str(e)[:120])
        self.tg.send(f"🛑 Stopped. Cancelled {n} run(s); the schedule is paused. Nothing is uploaded until you "
                     f"/resume." + (f"\n⚠️ {'; '.join(errs)}" if errs else ""), [[("▶️ Resume", "resume")]])

    def now(self, idea="", name=""):
        st = self.st()
        if st.get("stopped"):
            self.tg.send("🛑 The emergency stop is on. /resume first.")
            return
        busy = self.active_runs()
        self.gh.dispatch("daily-short.yml", idea=idea, name=name, upload="true",
                         slot="Your idea (now)" if idea else "Made now (by request)")
        self.dispatched = True
        self.change(lambda st: S.note(st, f"now: {idea[:80] or '5 ideas'}"), "now")
        wait = "" if not busy else " One is already in production, so this one starts right after it."
        self.tg.send((f"✍️ Making your idea now:\n{idea}" if idea else
                      "🎬 Starting a video now: 5 ideas arrive here in a few minutes.") + wait)

    def custom_ask(self):
        self.change(lambda st: st.update(pending={"what": "custom", "at": time.time()}), "custom: waiting")
        self.tg.send("✍️ Send your idea in one message (e.g. \"In this town, ...\"). /cancel to drop it.")

    # ------------------------------------------------------------------ drafts
    def drafts(self):
        held = sorted((d for d in self.st().get("drafts", {}).values() if d.get("status") == "held"),
                      key=lambda d: d.get("at", ""), reverse=True)
        if not held:
            self.tg.send("🗂 No drafts waiting. Videos wait here when automatic publishing is off or a video "
                         "scores under the quality bar (/settings).")
            return
        for d in held[:8]:
            self.tg.send(self.draft_text(d), self.draft_buttons(d["name"]))

    @staticmethod
    def draft_text(d):
        sc = f" · critic {d['score']}/100" if d.get("score") is not None else ""
        return (f"🗂 Draft: {d.get('title') or d['name']}{sc}\n{d.get('first_line', '')}\n"
                f"Held: {d.get('why', '')} ({d.get('at', '')} UTC)")

    @staticmethod
    def draft_buttons(name):
        return [[("▶️ Preview", f"dp:{name}"), ("✅ Approve + upload", f"da:{name}")],
                [("❌ Reject", f"dr:{name}"), ("🔁 Redo", f"dx:{name}")]]

    def draft(self, action, name):
        d = self.st().get("drafts", {}).get(name)
        if not d or d.get("status") != "held":
            self.tg.send(f"That draft is no longer waiting ({(d or {}).get('status', 'not found')}).")
            return
        if action == "dp":
            if d.get("tg_file_id"):
                self.tg.send_video(d["tg_file_id"], f"🗂 Preview: {d.get('title') or name}")
                self.tg.send("What should happen to it?", self.draft_buttons(name))
            else:
                self.tg.send("No preview copy was saved for this one; the full file is in its run: "
                             f"https://github.com/{REPO}/actions/runs/{d.get('run', '')}", self.draft_buttons(name))
            return
        if action == "da":
            self.gh.dispatch("publish-draft.yml", name=name, run_id=str(d.get("run", "")))
            new, msg = "approved", f"✅ Approved: uploading \"{d.get('title') or name}\" now; the link follows."
        elif action == "dr":
            new, msg = "rejected", f"❌ Rejected \"{d.get('title') or name}\". It will not be uploaded."
        else:
            self.gh.dispatch("daily-short.yml", idea=d.get("first_line", ""), name=f"{name}_v2", upload="true",
                             slot="Redo of a draft")
            self.dispatched = True
            new, msg = "redo", f"🔁 Re-making \"{d.get('title') or name}\" from its idea; it arrives like any video."

        def fn(st):
            st["drafts"][name]["status"] = new
            S.note(st, f"draft {name}: {new}")
        self.change(fn, f"draft {name}: {new}")
        self.tg.send(msg)

    # ------------------------------------------------------------------ info
    def narrator(self):
        m = re.search(r'"elevenlabs_voice":\s*"(\w+)"', (ROOT / "settings.py").read_text())
        used = m[1] if m else "?"
        ok = "✅ the engine uses it" if used == S.NARRATOR else f"⚠️ the engine's settings.py says {used}"
        self.tg.send(f"🎙 Narrator (owner's permanent choice, locked; not changeable from Telegram)\n"
                     f"Voice ID: {S.NARRATOR} ({ok})\nModel: ElevenLabs eleven_v3, natural delivery (~126 words/min)\n"
                     f"If ElevenLabs fails, the free Microsoft voice stands in and the post says so.\n"
                     + self.elevenlabs_line())

    def elevenlabs_line(self):
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            return "ElevenLabs credits: not visible here."
        try:
            req = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": key})
            with urllib.request.urlopen(req, timeout=20) as r:
                sub = json.load(r)
            used, lim = sub.get("character_count", 0), sub.get("character_limit", 0)
            reset = sub.get("next_character_count_reset_unix")
            when = f", resets {datetime.fromtimestamp(reset, timezone.utc):%d %b}" if reset else ""
            return f"ElevenLabs credits: {lim - used:,} left of {lim:,} this month{when} (shared account)."
        except urllib.error.HTTPError as e:
            return (f"ElevenLabs credits: this API key may not read the balance (HTTP {e.code}); the per-video "
                    f"character counts above are exact.")
        except Exception as e:  # noqa: BLE001
            return f"ElevenLabs credits: couldn't read ({type(e).__name__})."

    def analytics(self):
        p = ROOT / "bot" / "retention.json"
        if not p.exists():
            self.tg.send("📈 No retention report yet.", [[("🔄 Refresh now", "anrefresh")]])
            return
        d = json.loads(p.read_text())
        vids = [v for v in d.get("videos", []) if v.get("views")]
        lines = [f"📈 Retention (YouTube, report of {d.get('date', '?')}; refreshed Mon + Thu)"]
        if vids:
            tot = sum(v["views"] for v in vids)
            avg = sum(v.get("avg_view_pct") or 0 for v in vids) / len(vids)
            lines.append(f"{len(vids)} videos · {tot:,} views · average viewed {avg:.0f}%")
            lines.append("\nBest kept (average % viewed):")
            for v in sorted(vids, key=lambda v: v.get("avg_view_pct") or 0, reverse=True)[:5]:
                lines.append(f"• {v.get('title', v.get('name'))[:40]}: {v.get('avg_view_pct')}% · {v['views']:,} views")
            lines.append("\nNewest:")
            for v in sorted(vids, key=lambda v: v.get("at", ""), reverse=True)[:5]:
                lines.append(f"• {v.get('title', v.get('name'))[:40]}: {v.get('avg_view_pct')}% · {v['views']:,} views")
        else:
            lines.append("No views recorded yet.")
        lines.append("\nThe lessons from these feed the next scripts (bot/lessons.md).")
        self.tg.send("\n".join(lines), [[("🔄 Refresh now (sends the full report)", "anrefresh")]])

    def analytics_refresh(self):
        self.gh.dispatch("retention.yml", telegram="true")
        self.tg.send("🔄 Reading YouTube now; the full report arrives here in ~5 min.")

    def costs(self):
        since = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
        n, turns, minutes, eq, chars = 0, 0, 0.0, 0.0, 0
        try:
            import videos
            recs = [r for r in videos.published_records() if r.get("at", "") >= since]
        except Exception:  # noqa: BLE001
            recs = []
        for r in recs:
            d = ROOT / "videos" / r["name"]
            try:
                m = json.loads((d / "meta.json").read_text())
            except (OSError, ValueError):
                m = {}
            cu = m.get("claude") or {}
            n += 1
            turns += cu.get("turns", 0)
            minutes += cu.get("minutes", 0)
            eq += cu.get("cost_equiv_usd", 0)
            used = (d / "audio" / "voice_used.txt")
            if used.exists() and used.read_text().startswith("elevenlabs") and (d / "script.txt").exists():
                chars += len((d / "script.txt").read_text())
        lines = ["💷 Usage and costs (last 30 days)", f"Videos published: {n}",
                 "Cash spent: $0 (GitHub Actions is free for this public repo; no paid APIs, no new subscriptions)"]
        if n:
            lines.append(f"Claude (your existing plan, no bill): {turns} turns, {minutes:.0f} min, "
                         f"≈${eq:.2f} at API prices (≈${eq / n:.2f} a video)")
        lines.append(f"ElevenLabs narration: ≈{chars:,} characters used by these videos")
        lines.append(self.elevenlabs_line())
        self.tg.send("\n".join(lines))

    def retry(self, run_id):
        try:
            self.gh.rerun_failed(run_id)
            self.tg.send("🔁 Re-running only the failed part of that production; the video arrives as usual.")
        except Exception as e:  # noqa: BLE001
            self.tg.send(f"⚠️ Couldn't retry it ({str(e)[:150]}). /now starts a fresh one.")

    # ------------------------------------------------------------------ routing
    def handle_text(self, text):
        """A message from the owner's chat. Returns True if it was handled."""
        t = text.strip()
        cmd = re.match(r"^/(\w+)(?:@\w+)?\s*(.*)$", t, re.S)
        st = self.st()
        pend = st.get("pending") or {}
        if not cmd:
            if pend.get("what") == "custom" and time.time() - pend.get("at", 0) < 3600:
                self.change(lambda s: s.update(pending=None), "custom: received")
                self.now(idea=t)
                return True
            return False
        c, arg = cmd[1].lower(), cmd[2].strip()
        if pend and c != "custom":
            self.change(lambda s: s.update(pending=None), "pending cleared")
        if c in ("videos", "video"):
            import videos
            r = videos.command(t)
            if r:
                videos.save_record(r)
        elif c == "ideas":                    # the studio bot's word for it
            self.now()
        elif c in ("start", "menu"):
            self.menu()
        elif c == "help":
            self.help()
        elif c == "custom":
            self.now(idea=arg) if arg else self.custom_ask()
        elif c == "cancel":
            self.tg.send("OK, dropped.")
        elif c in ("now", "status", "settings", "drafts", "pause", "resume", "narrator", "analytics", "costs"):
            getattr(self, c)()
        elif c == "stop":
            self.stop_ask()
        else:
            self.tg.send("I don't know that one. /help lists the commands.")
        return True

    def handle_button(self, cb):
        """A button press (callback_query) from the owner's chat."""
        data = cb.get("data") or ""
        mid = (cb.get("message") or {}).get("message_id")
        self.tg.answer(cb["id"])
        if data == "settings":
            self.settings()
        elif data.startswith("set:"):
            self.set(data[4:], mid)
        elif data.startswith("slot:"):
            self.set(data, mid)
        elif data == "stop":
            self.stop_ask()
        elif data == "stop!":
            self.stop()
        elif data == "custom":
            self.custom_ask()
        elif data == "videos":
            self.handle_text("/videos")
        elif data == "anrefresh":
            self.analytics_refresh()
        elif data.startswith("retry:"):
            self.retry(data[6:])
        elif data[:3] in ("dp:", "da:", "dr:", "dx:"):
            self.draft(data[:2], data[3:])
        elif data == "close":
            try:
                self.tg.edit(mid, "✔️ Closed.")
            except Exception:  # noqa: BLE001
                pass
        elif data in ("menu", "status", "now", "drafts", "pause", "resume", "narrator", "analytics", "costs"):
            getattr(self, data)()
        elif data.startswith("pick:"):
            self.tg.send("That idea list has closed (the bot already chose).")
        else:
            self.tg.send("That button has expired. /menu shows the current ones.")

    def safe(self, fn, *a):
        try:
            return fn(*a)
        except Exception as e:  # noqa: BLE001 - one bad command must never stop the listener or a pick
            print(f"control failed: {type(e).__name__}: {e}")
            try:
                self.tg.send(f"Sorry, that hit a problem ({type(e).__name__}); please try again in a minute.")
            except Exception:  # noqa: BLE001
                pass
            return True
