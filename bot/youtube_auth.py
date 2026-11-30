#!/usr/bin/env python3
"""One-time YouTube sign-in for the daily-short bot. Run it in the normal terminal (not in Claude):

    cd ~/town-shorts && python3 bot/youtube_auth.py

1. Asks once for the Google app's Client ID and Client secret (typing hidden) if keys.env doesn't have them.
   They're in Google Cloud console -> APIs & Services -> Credentials -> your OAuth client.
2. Opens Google sign-in. Pick the account, then the CHANNEL you want videos uploaded to.
3. Saves the new login into keys.env as YT_REFRESH_TOKEN (never printed) and tells you the channel name.
Uses only Python's standard library.
"""
import base64
import getpass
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


def post(url, data):
    try:
        with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode(), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b"{}")
        sys.exit(f"Google said no: {body.get('error')} - {body.get('error_description', '')}")


def main():
    keys = read_keys()
    for name, label in (("YT_CLIENT_ID", "Client ID"), ("YT_CLIENT_SECRET", "Client secret")):
        if not keys.get(name):
            v = getpass.getpass(f"Paste the Google app's {label} (typing is hidden), then Enter: ").strip()
            if not v:
                sys.exit("Nothing pasted, stopping.")
            save_key(name, v)
            keys[name] = v
    cid, csec = keys["YT_CLIENT_ID"], keys["YT_CLIENT_SECRET"]

    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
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
    print("  2. When it asks which CHANNEL, pick the Roblox story channel.")
    print("  3. Allow access. (If Google warns the app isn't verified: Advanced -> Go to ... -> Continue.)\n")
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

    save_key("YT_REFRESH_TOKEN", tok["refresh_token"])
    ch = items[0]
    print(f"\n✅ Saved to keys.env. Videos will upload to: \"{ch['snippet']['title']}\" "
          f"(https://youtube.com/channel/{ch['id']})")
    print("Now go back to Claude and say \"done\".")
    os._exit(0)


if __name__ == "__main__":
    main()
