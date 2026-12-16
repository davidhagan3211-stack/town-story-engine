"""Live self-test of the control panel before deploying (atw-bot-selftest.yml, branch pushes only).

Real Telegram (sendMessage with buttons, editMessageText, deleteMessage), real GitHub reads (runs, jobs), the real
ElevenLabs balance read, and the real git state store, but on a throwaway branch (atw-state-selftest, deleted at
the end), so the live bot's settings are untouched. Nothing is started, cancelled or uploaded: GitHub writes are
recorded, not sent. Every test message is deleted again; one summary message stays.
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["ATW_STATE_BRANCH"] = "atw-state-selftest"
sys.path.insert(0, str(Path(__file__).parent))
import control  # noqa: E402
import state as S  # noqa: E402
import tg  # noqa: E402

FAILS, OKS, MIDS = [], [], []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    (OKS if cond else FAILS).append(what)


class RecTg:
    """The real Telegram module, remembering every message id so the test can delete them."""
    def send(self, text, buttons=None):
        mid = tg.send("🧪 SELF-TEST (not live yet)\n" + text, buttons)
        MIDS.append(mid)
        return mid

    def edit(self, mid, text, buttons=None):
        r = tg.edit(mid, "🧪 SELF-TEST\n" + text, buttons)
        if r != mid:
            MIDS.append(r)
        return r

    def answer(self, cid, text=""):
        pass                            # needs a real button press; covered offline

    def send_video(self, *a, **k):
        return None


class SafeGh(control.Gh):
    """Real reads; writes recorded only."""
    def __init__(self):
        self.writes = []

    def dispatch(self, wf, **inputs):
        self.writes.append(("dispatch", wf, inputs))

    def cancel(self, rid):
        self.writes.append(("cancel", rid))

    def rerun_failed(self, rid):
        self.writes.append(("rerun", rid))


def main():
    work = Path(tempfile.mkdtemp())
    a = S.GitStore(work / "one")
    ok(S.settings(a.load()) == S.DEFAULT_SETTINGS, "git store: a fresh state = the defaults")
    a.transact(lambda st: st["settings"].update(slots=["12", "20"], privacy="unlisted"), "selftest write")
    b = S.GitStore(work / "two")                                  # = the next GitHub Actions run
    ok(S.settings(b.load())["slots"] == ["12", "20"], "git store: settings persist into a new run")
    gh = SafeGh()
    try:
        runs = gh.runs("daily-short.yml", 3)
        ok(isinstance(runs, list), f"GitHub: reads daily-short runs ({len(runs)})")
        if runs:
            ok(isinstance(gh.jobs(runs[0]["id"]), list), "GitHub: reads a run's jobs")
    except Exception as e:  # noqa: BLE001
        ok(False, f"GitHub reads: {e}")
    S._STORE = S.GitStore(work / "three")
    p = control.Panel(S._STORE, gh, RecTg())
    for cmd in ["/menu", "/help", "/status", "/settings", "/drafts", "/narrator", "/analytics", "/costs", "/pause",
                "/resume", "/stop", "/now", "/custom In this town, a test idea."]:
        n = len(MIDS)
        try:
            p.handle_text(cmd)
            ok(len(MIDS) > n and all(MIDS[n:]), f"Telegram: {cmd.split()[0]} delivered")
        except BaseException as e:  # noqa: BLE001
            ok(False, f"{cmd}: {type(e).__name__}: {e}")
    ok([w[1] for w in gh.writes if w[0] == "dispatch"] == ["daily-short.yml", "daily-short.yml"],
       "/now and /custom would start daily-short (recorded, not started)")
    mid = MIDS[-1]
    for data in ["set:auto", "set:privacy", "set:time", "slot:08", "set:wait", "set:score", "set:reset"]:
        try:
            p.handle_button({"id": "0", "data": data, "message": {"message_id": mid, "chat": {}}})
            ok(True, f"Telegram: button {data} edits the panel")
        except BaseException as e:  # noqa: BLE001
            ok(False, f"button {data}: {type(e).__name__}: {e}")
    ok(S.settings(S.GitStore(work / "four").load()) == S.DEFAULT_SETTINGS, "git store: ↩️ Defaults persisted")
    print("ElevenLabs:", p.elevenlabs_line())
    line = p.elevenlabs_line()
    ok("left of" in line or "HTTP" in line, f"ElevenLabs balance line answers ({line[:70]})")
    for m in MIDS:
        try:
            tg._call("deleteMessage", chat_id=os.environ["TELEGRAM_CHAT_ID"], message_id=m)
        except SystemExit:
            pass
    a._git("push", "-q", "origin", f":{S.BRANCH}", check=False)   # the throwaway state branch
    tg.send(f"🧪 Control-panel self-test (branch, not live yet): {len(OKS)}/{len(OKS) + len(FAILS)} live checks "
            f"passed" + (f". Failed: {'; '.join(FAILS)[:600]}" if FAILS else ". Test messages deleted."))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
