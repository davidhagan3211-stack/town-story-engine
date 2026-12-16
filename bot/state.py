"""Persistent And Then What bot state: settings, drafts and the slot log (stdlib only).

One JSON file, `state.json`, on this repository's own git branch `atw-state` (adapted from the Stick Happens studio's
store, copied, not shared: the two bots never read or write each other's state). It survives every GitHub Actions
run; its git history is the audit log of every settings change. Each change is a transaction: fetch the newest
state, apply a function, commit, push; a rejected push (another job wrote first) retries on the newest state.

    GitStore(workdir)   in GitHub Actions (push rights through the checkout's GITHUB_TOKEN)
    FileStore(path)     tests and local dry runs
    store()             the right one for where we run (ATW_STATE_FILE = a FileStore, for tests)

The defaults reproduce the bot exactly as it ran before the control system (2026-12-16): two videos a day at
08:00 and 16:00 UK, uploaded PUBLIC as soon as they are ready, 60 min to pick an idea, no quality hold.
"""
import copy
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

BRANCH = os.environ.get("ATW_STATE_BRANCH", "atw-state")
NARRATOR = "bCTo4vDa5KCnTm120jcQ"          # permanent And Then What narrator (owner, 2026-12-16): locked
SLOT_CHOICES = ["08", "12", "16", "20"]     # UK hours a production can start (atw-slots.yml runs at each)

DEFAULT_SETTINGS = {
    "auto_publish": True,      # on: upload when ready; off: every video waits in /drafts for approve/reject/redo
    "privacy": "public",       # public | unlisted | private
    "publish_at": "asap",      # "asap" or a UK time "HH:MM" (YouTube publishes it then, by its own schedule)
    "slots": ["08", "16"],     # UK start hours; len = videos per day
    "pick_wait": 60,           # minutes to wait for your 1-5 reply; 0 = choose the top idea automatically
    "min_score": 0,            # critic score (0-100) needed to publish by itself; below = held as a draft; 0 = off
}


def empty_state():
    return {"version": 1, "paused": False, "stopped": False, "settings": dict(DEFAULT_SETTINGS),
            "drafts": {}, "slots_done": {}, "log": []}


def settings(st):
    """The settings with every default filled in (older states keep working)."""
    return {**DEFAULT_SETTINGS, **(st.get("settings") or {})}


def norm(st):
    base = empty_state()
    for k, v in base.items():
        st.setdefault(k, v)
    st["settings"] = settings(st)
    return st


def note(st, text):
    """One line in the audit log (kept short: the last 200)."""
    st.setdefault("log", []).append(f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime())} {text}")
    del st["log"][:-200]


class FileStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        return norm(json.loads(self.path.read_text()) if self.path.exists() else empty_state())

    def transact(self, fn, msg="atw"):
        st = self.load()
        before = copy.deepcopy(st)
        out = fn(st)
        if st != before:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False))
            os.replace(tmp, self.path)
        return out


class GitStore:
    """A small separate clone of the state branch (created on first use as an orphan branch)."""

    def __init__(self, workdir, remote=None):
        self.dir = Path(workdir)
        self.remote = remote or subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True,
                                               text=True, check=True).stdout.strip()
        self._init()

    def _git(self, *a, check=True):
        return subprocess.run(["git", "-C", str(self.dir), *a], capture_output=True, text=True, check=check)

    def _init(self):
        if (self.dir / ".git").exists():
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        self._git("init", "-q")
        self._git("remote", "add", "origin", self.remote)
        self._git("config", "user.name", "atw-bot")
        self._git("config", "user.email", "atw-bot@users.noreply.github.com")
        # reuse the checkout's credentials (actions/checkout stores them as an extraheader; never printed)
        hdr = subprocess.run(["git", "config", "--get-regexp", r"http\..*\.extraheader"], capture_output=True,
                             text=True).stdout.strip()
        if hdr:
            k, v = hdr.split(" ", 1)
            self._git("config", k, v)

    def _sync(self):
        if self._git("fetch", "-q", "--depth", "1", "origin", BRANCH, check=False).returncode == 0:
            self._git("checkout", "-q", "-B", BRANCH, "FETCH_HEAD")
            self._git("reset", "-q", "--hard", "FETCH_HEAD")
            return
        if not self._git("rev-parse", "--verify", "-q", "HEAD", check=False).stdout.strip():
            self._git("checkout", "-q", "--orphan", BRANCH)
            (self.dir / "state.json").write_text(json.dumps(empty_state(), indent=1))
            (self.dir / "README.md").write_text("And Then What Telegram bot state (bot/state.py): settings, drafts, "
                                                "slot log. Written by the bot; git history = audit log.\n")
            self._git("add", "-A")
            self._git("commit", "-q", "-m", "atw state: start")
            self._git("push", "-q", "origin", BRANCH, check=False)

    def load(self):
        self._sync()
        p = self.dir / "state.json"
        return norm(json.loads(p.read_text()) if p.exists() else empty_state())

    def transact(self, fn, msg="atw"):
        for attempt in range(8):
            st = self.load()
            before = copy.deepcopy(st)
            out = fn(st)
            if st == before:
                return out
            (self.dir / "state.json").write_text(json.dumps(st, indent=1, ensure_ascii=False))
            self._git("add", "state.json")
            self._git("commit", "-q", "-m", msg[:200])
            if self._git("push", "-q", "origin", f"HEAD:{BRANCH}", check=False).returncode == 0:
                return out
            time.sleep(1 + attempt * 2)                 # someone else wrote first: redo on the newest state
        raise RuntimeError("atw state push kept failing")


_STORE = None


def store():
    global _STORE
    if _STORE is None:
        f = os.environ.get("ATW_STATE_FILE")
        _STORE = FileStore(f) if f else GitStore(Path(tempfile.gettempdir()) / "atw-state")
    return _STORE


def load_safe():
    """Settings for a production job: never let a state problem stop a video (falls back to the defaults)."""
    try:
        return store().load()
    except Exception as e:  # noqa: BLE001
        print(f"atw state unreadable, using defaults: {type(e).__name__}: {e}")
        return empty_state()
