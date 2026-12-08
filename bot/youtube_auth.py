#!/usr/bin/env python3
"""One-time YouTube sign-in for the daily-short bot. Run it in the normal terminal (not in Claude):

    cd ~/town-shorts && python3 bot/youtube_auth.py               (the upload login)
    cd ~/town-shorts && python3 bot/youtube_auth.py --analytics   (a separate read-only login for retention data;
                                                                    the upload login is left alone)

1. Reads the Google app's Client ID and secret from the Desktop-app file you downloaded (client_secret_*.json in
   ~/town-shorts or your home folder) and copies them into keys.env. Nothing is printed.
2. Opens Google sign-in. Pick the account, then the CHANNEL you want videos uploaded to.
3. Saves the new login into keys.env as YT_REFRESH_TOKEN (never printed) and tells you the channel name.
Uses only Python's standard library.
"""
import base64
import hashlib
import json
import os
import secrets
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

KEYS = Path(__file__).resolve().parent.parent / "keys.env"
PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
# --analytics: a SEPARATE read-only login for bot/retention.py (user, 2026-12-08). The upload login
# (YT_REFRESH_TOKEN) is never touched, so uploads can't break and can't go to the wrong channel.
ANALYTICS_SCOPES = ("https://www.googleapis.com/auth/youtube.readonly "
                    "https://www.googleapis.com/auth/yt-analytics.readonly")
REPO = "davidhagan3211-stack/town-story-engine"


def read_keys():
    out = {}
    if KEYS.exists():
        for line in KEYS.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def save_key(name, value):
    lines = KEYS.read_text().splitlines() if KEYS.exists() else []
    lines = [l for l in lines if not l.split("=", 1)[0].strip() == name] + [f"{name}={value}"]
    tmp = KEYS.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, KEYS)


def client_from_json():
    """The Desktop-app client file downloaded from Google Cloud (client_secret_*.json), newest first."""
    found = sorted(list(KEYS.parent.glob("client_secret*.json")) + list(Path.home().glob("client_secret*.json")),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    for f in found:
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        c = d.get("installed") or d.get("web") or {}
        if c.get("client_id") and c.get("client_secret"):
            where = "~/town-shorts" if f.parent == KEYS.parent else "your home folder"
            print(f"Using the Google app file in {where} ({'Desktop app' if 'installed' in d else 'Web app'}).")
            return c["client_id"].strip(), c["client_secret"].strip()
    sys.exit("No Google client file found. Download it from Google Cloud console -> APIs & Services -> "
             "Credentials -> your Desktop OAuth client -> Download JSON, and put it in ~/town-shorts.")


def post(url, data):
    try:
        with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode(), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b"{}")
        sys.exit(f"Google said no: {body.get('error')} - {body.get('error_description', '')}")


def channel_of_last_upload(auth):
    """The channel id of the newest upload in used_ideas.txt (= And Then What), to check the analytics login."""
    import re
    used = KEYS.parent / "used_ideas.txt"
    ids = re.findall(r"youtube\.com/shorts/([\w-]{11})", used.read_text() if used.exists() else "")
    if not ids:
        return None
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=snippet&id=" + ids[-1],
                                 headers=auth)
    with urllib.request.urlopen(req, timeout=30) as r:
        items = json.load(r).get("items", [])
    return items[0]["snippet"]["channelId"] if items else None


def store_secret(name, value):
    """Copy a key into the GitHub repo's secrets with gh (value on stdin, never printed or in the command line)."""
    import shutil
    import subprocess
    gh = shutil.which("gh") or str(Path.home() / ".local/bin/gh")
    try:
        r = subprocess.run([gh, "secret", "set", name, "-R", REPO], input=value, text=True, capture_output=True,
                           timeout=60)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def analytics_check(auth, channel):
    """One tiny YouTube Analytics request: is the API switched on in this Google project?"""
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": "2026-11-01", "endDate": "2026-11-02",
                                "metrics": "views"})
    try:
        urllib.request.urlopen(urllib.request.Request(
            "https://youtubeanalytics.googleapis.com/v2/reports?" + q, headers=auth), timeout=30).read()
        return None
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        m = __import__("re").search(r"https://console\.developers\.google\.com/apis/api/[^\s\"]+", body)
        return m[0] if m else f"HTTP {e.code}"


def main():
    analytics = "--analytics" in sys.argv
    if analytics:
        k = read_keys()
        cid, csec = k.get("YT_CLIENT_ID"), k.get("YT_CLIENT_SECRET")
        if not (cid and csec):
            cid, csec = client_from_json()
    else:
        cid, csec = client_from_json()
        save_key("YT_CLIENT_ID", cid)          # replaces anything pasted earlier
        save_key("YT_CLIENT_SECRET", csec)

    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": ANALYTICS_SCOPES if analytics else SCOPES,
        "access_type": "offline", "prompt": "select_account consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})

    got = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" not in q and "error" not in q:
                self.send_response(404); self.end_headers(); return
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.end_headers()
            self.wfile.write(b"Signed in! You can close this tab and go back to the terminal.")
            done.set()

        def log_message(self, *a):
            pass

    try:
        srv = HTTPServer(("127.0.0.1", PORT), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except OSError as e:
        print(f"(Couldn't listen on port {PORT}: {e}. You'll paste the address instead.)")

    print("\nOpening Google sign-in in your browser.")
    print("  1. Pick your Google account.")
    print("  2. When it asks which CHANNEL, pick the Roblox story channel (And Then What).")
    print("  3. Allow access" + (" (read-only: view your YouTube account + view YouTube Analytics reports)" if analytics
                                 else "") + ". (If Google warns the app isn't verified: Advanced -> Go to ... -> "
          "Continue.)\n")
    print("If the browser doesn't open, copy this link into it:\n\n" + url + "\n")
    webbrowser.open(url)
    print("Waiting for you to finish signing in...")
    print("(If the browser ends on an error page instead, copy the FULL address from its address bar,")
    print(" paste it here and press Enter.)")

    def from_paste():
        try:
            line = input("> ").strip()
        except EOFError:
            return
        q = urllib.parse.parse_qs(urllib.parse.urlparse(line).query)
        if q:
            got.update({k: v[0] for k, v in q.items()})
            done.set()

    threading.Thread(target=from_paste, daemon=True).start()
    done.wait()

    if got.get("error"):
        sys.exit(f"Sign-in stopped: {got['error']}. If it said 'access blocked', add this Google account as a "
                 f"test user on the app's OAuth consent screen (or publish the app), then run this again.")
    if got.get("state") != state:
        sys.exit("That sign-in didn't match (state check failed). Run this again.")

    tok = post("https://oauth2.googleapis.com/token", {
        "code": got["code"], "client_id": cid, "client_secret": csec, "redirect_uri": REDIRECT,
        "grant_type": "authorization_code", "code_verifier": verifier})
    if not tok.get("refresh_token"):
        sys.exit("Google didn't hand out a long-term login. Run this again (it asks for consent each time).")

    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                 headers={"Authorization": f"Bearer {tok['access_token']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        items = json.load(r).get("items", [])
    if not items:
        sys.exit("Signed in, but this account has no YouTube channel. Nothing saved: run again and pick the channel.")

    ch = items[0]
    if analytics:
        auth = {"Authorization": f"Bearer {tok['access_token']}"}
        want = channel_of_last_upload(auth)
        if want and ch["id"] != want:
            sys.exit(f"That was \"{ch['snippet']['title']}\", not the channel the bot uploads to. Nothing saved: "
                     f"run again and pick And Then What.")
        save_key("YT_ANALYTICS_REFRESH_TOKEN", tok["refresh_token"])
        print(f"\n✅ Analytics login saved to keys.env for \"{ch['snippet']['title']}\" (read-only; uploads unchanged).")
        if store_secret("YT_ANALYTICS_REFRESH_TOKEN", tok["refresh_token"]):
            print("✅ Copied to GitHub as the secret YT_ANALYTICS_REFRESH_TOKEN.")
        else:
            print("⚠️ Couldn't copy it to GitHub. Run:  gh secret set YT_ANALYTICS_REFRESH_TOKEN -R " + REPO +
                  "  and paste the YT_ANALYTICS_REFRESH_TOKEN value from keys.env when it asks.")
        bad = analytics_check(auth, ch["id"])
        if bad:
            print("⚠️ One more step: YouTube Analytics isn't switched on for this Google app yet. Open this link, "
                  "press ENABLE (free), then you're done:\n   " + bad)
        else:
            print("✅ YouTube Analytics answered. Retention data is ready.")
        print("Now go back to Claude and say \"done\".")
        os._exit(0)
    save_key("YT_REFRESH_TOKEN", tok["refresh_token"])
    print(f"\n✅ Saved to keys.env. Videos will upload to: \"{ch['snippet']['title']}\" "
          f"(https://youtube.com/channel/{ch['id']})")
    print("Now go back to Claude and say \"done\".")
    os._exit(0)


if __name__ == "__main__":
    main()
