"""Connect YouTube Analytics (read-only) for And Then What from an iPhone: no Chromebook, no terminal.

Reuses Minute Mayhem's browser sign-in (survive-shorts channel2/studio/webauth.py + the GitHub Pages callback
https://davidhagan3211-stack.github.io/survive-shorts/oauth/, same protocol and relay):
    1. This script (GitHub Actions, analytics-connect.yml) makes a one-time session: a P-256 key pair, a nonce
       (CSRF state) and a PKCE verifier, kept in memory only. Telegram gets a "Sign in with Google" button.
    2. Google sends Safari to the callback page, which encrypts {code, state} to the session's public key and
       posts only ciphertext to the ntfy.sh topic named after the nonce. The code never reaches Telegram or a log.
    3. The script decrypts it, swaps the code (PKCE verifier + client secret, held only here) for a READ-ONLY
       login (youtube.readonly + yt-analytics.readonly), and reads which channel it belongs to.
    4. The channel must be the one the existing upload login belongs to (read here, not changed), and never Never
       Solved or Minute Mayhem. Then the refresh token is saved as the GitHub secret ATW_ANALYTICS_REFRESH_TOKEN
       (stdin to `gh secret set`, never printed), Telegram confirms, and a real retention report runs.

Secrets: ATW_ANALYTICS_CLIENT_ID / ATW_ANALYTICS_CLIENT_SECRET (Minute Mayhem's "Web application" client, which
already lists the callback page as its redirect), GH_SECRETS_TOKEN (saves the secret), the upload login YT_* (read
only, to learn the channel id), TELEGRAM_*. The upload login is never modified. A refused login is discarded but
NOT revoked: a revoke could cut Minute Mayhem's grant on the same client if the wrong channel was picked.
"""
import base64
import hashlib
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SCOPES = "https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly"
REDIRECT = "https://davidhagan3211-stack.github.io/survive-shorts/oauth/"
RELAY = "https://ntfy.sh/"
INFO = b"minute-mayhem-oauth-v1"          # the callback page's protocol label (shared, not a channel name)
LIFETIME = 15 * 60
FORBIDDEN = {"UCHFDT1uFqnRunOdmbb1Mm6Q": "Never Solved", "UCIvYzCDl30jmX1rMyHDcEpw": "Minute Mayhem"}
SECRET_NAME = "ATW_ANALYTICS_REFRESH_TOKEN"
REPO = os.environ.get("GITHUB_REPOSITORY", "davidhagan3211-stack/town-story-engine")
GUIDE = f"https://github.com/{REPO}/blob/claude/keen-knuth-amfuv4/ANALYTICS_IPHONE.md"


class AuthError(Exception):
    pass


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def http(url, data=None, headers=None, timeout=30):
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": "atw-bot"}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def jget(url, tok):
    s, b = http(url, headers={"Authorization": f"Bearer {tok}"})
    try:
        return s, json.loads(b)
    except ValueError:
        return s, {}


# ---------------------------------------------------------------- the hand-over (mirrors webauth.Session)
class Session:
    def __init__(self, client_id, bot_username="", clock=time.time):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        self.client_id, self.clock = client_id, clock
        self.priv = ec.generate_private_key(ec.SECP256R1())
        self.nonce = secrets.token_bytes(18)
        self.verifier = b64u(secrets.token_bytes(48))
        self.created = clock()
        pub = self.priv.public_key().public_bytes(serialization.Encoding.X962,
                                                  serialization.PublicFormat.UncompressedPoint)
        self.state = ".".join(["v1", b64u(self.nonce), b64u(pub)] + ([bot_username] if bot_username else []))
        self.topic = "mm-" + b64u(self.nonce)

    def url(self):
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": self.client_id, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
            "access_type": "offline", "prompt": "select_account consent", "include_granted_scopes": "false",
            "code_challenge": b64u(hashlib.sha256(self.verifier.encode()).digest()),
            "code_challenge_method": "S256", "state": self.state})

    def decrypt(self, msg):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        if not msg.startswith("v1."):
            raise AuthError("unknown message format")
        raw = unb64u(msg[3:])
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw[:65])
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=self.nonce, info=INFO).derive(
            self.priv.exchange(ec.ECDH(), peer))
        body = json.loads(AESGCM(key).decrypt(raw[65:77], raw[77:], self.nonce))
        if body.get("state") != self.state:
            raise AuthError("state mismatch")
        return body

    def poll(self, fetch=http):
        s, body = fetch(f"{RELAY}{self.topic}/json?poll=1&since={int(self.created) - 5}")
        if s != 200:
            raise AuthError(f"relay HTTP {s}")
        for line in body.decode().splitlines():
            try:
                m = json.loads(line)
                if m.get("event") == "message" and m.get("message"):
                    return self.decrypt(m["message"].strip())
            except Exception:
                continue                    # not ours / tampered: keep waiting
        return None

    def exchange(self, code, secret, fetch=http):
        s, body = fetch("https://oauth2.googleapis.com/token", {
            "code": code, "client_id": self.client_id, "client_secret": secret, "redirect_uri": REDIRECT,
            "grant_type": "authorization_code", "code_verifier": self.verifier})
        try:
            j = json.loads(body)
        except ValueError:
            j = {}
        if s != 200 or "access_token" not in j:
            raise AuthError(f"Google refused the code: {j.get('error', s)} {j.get('error_description', '')}".strip())
        if not j.get("refresh_token"):
            raise AuthError("Google gave no long-term login. Run the sign-in again (it asks for consent each time).")
        granted = set(j.get("scope", "").split())
        return j, [s.rsplit("/", 1)[1] for s in SCOPES.split() if granted and s not in granted]


# ---------------------------------------------------------------- helpers
def tg(text, button=None):
    import tg as T
    params = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": T.PREFIX + text, "disable_web_page_preview": "true"}
    if button:
        params["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": button[0], "url": button[1]}]]})
    T._call("sendMessage", **params)


def channel_of(tok):
    s, d = jget("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", tok)
    items = d.get("items") or []
    if s != 200 or not items:
        raise AuthError(f"couldn't read the channel (HTTP {s}: {(d.get('error') or {}).get('message', 'no channel')})")
    return {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}


def access_token(client_id, client_secret, refresh, fetch=http):
    s, b = fetch("https://oauth2.googleapis.com/token", {"client_id": client_id, "client_secret": client_secret,
                                                         "refresh_token": refresh, "grant_type": "refresh_token"})
    j = json.loads(b or b"{}")
    if s != 200 or "access_token" not in j:
        raise AuthError(f"refresh failed: {j.get('error', s)}")
    return j["access_token"]


def upload_channel():
    """The channel of the existing upload login: the only channel this analytics login may belong to (read only)."""
    return channel_of(access_token(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"],
                                   os.environ["YT_REFRESH_TOKEN"]))


def analytics_probe(tok):
    end = date.today().isoformat()
    start = (date.today() - timedelta(days=28)).isoformat()
    s, d = jget("https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(
        {"ids": "channel==MINE", "startDate": start, "endDate": end, "metrics": "views,averageViewPercentage"}), tok)
    if s == 200:
        row = (d.get("rows") or [[0, 0]])[0]
        return True, f"last 28 days: {int(row[0])} views, {row[1]:.0f} % viewed on average"
    return False, (d.get("error") or {}).get("message", f"HTTP {s}")[:200]


def gh_secret(name, value):
    env = {**os.environ, "GH_TOKEN": os.environ["GH_SECRETS_TOKEN"]}
    r = subprocess.run(["gh", "secret", "set", name, "-R", REPO], input=value, text=True, env=env,
                       capture_output=True)
    if r.returncode:
        raise AuthError(f"GitHub refused to save the secret: {r.stderr.strip()[:200]}")


def preflight(cid):
    """Plain-language problems that would make the sign-in fail, found before the user is sent to Google."""
    problems = []
    for k in ("ATW_ANALYTICS_CLIENT_ID", "ATW_ANALYTICS_CLIENT_SECRET", "GH_SECRETS_TOKEN"):
        if not os.environ.get(k):
            problems.append(f"the GitHub secret {k} is missing")
    if os.environ.get("GH_SECRETS_TOKEN"):
        env = {**os.environ, "GH_TOKEN": os.environ["GH_SECRETS_TOKEN"]}
        r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/secrets/public-key", "--jq", ".key_id"], env=env,
                           capture_output=True, text=True)
        if r.returncode:
            problems.append("GH_SECRETS_TOKEN can't save secrets in this repository (it may have expired)")
    if problems:
        return problems
    s, body = http(REDIRECT)
    if s != 200 or b"minute-mayhem-oauth" not in body:
        problems.append(f"the callback page isn't online (HTTP {s})")
    if not cid.endswith(".apps.googleusercontent.com") or " " in cid:
        problems.append("ATW_ANALYTICS_CLIENT_ID doesn't look like a Client ID (it should end in "
                        "\".apps.googleusercontent.com\"; maybe the secret was pasted there, or extra text was copied)")
    s, body = http(Session(cid).url())
    text = body.decode("utf-8", "replace") if s >= 400 else ""
    for key, why in (("redirect_uri_mismatch", f"the Google client doesn't list the callback {REDIRECT}"),
                     ("invalid_client", "Google doesn't recognise ATW_ANALYTICS_CLIENT_ID"),
                     ("deleted_client", "that Google client was deleted"),
                     ("disabled_client", "that Google client is disabled")):
        if key in text:
            problems.append(why)
    return problems


def main():
    cid = os.environ.get("ATW_ANALYTICS_CLIENT_ID", "").strip()
    csec = os.environ.get("ATW_ANALYTICS_CLIENT_SECRET", "").strip()
    problems = preflight(cid)
    if problems:
        tg("📈 YouTube Analytics: not ready to connect yet\n- " + "\n- ".join(problems) +
           f"\n\nNothing was changed. Steps: {GUIDE}")
        sys.exit("not ready: " + "; ".join(problems))
    want = upload_channel()
    print(f"upload login's channel: {want['title']} ({want['id']})")
    if want["id"] in FORBIDDEN:
        sys.exit("the upload login belongs to a forbidden channel; stopping")
    import tg as T
    bot = T._call("getMe").get("username", "")
    s = Session(cid, bot)
    tg(f"📈 Connect YouTube Analytics (read-only). The link works once, for 15 minutes.\n\n"
       f"1. Tap 🔐 Sign in with Google below.\n"
       f"2. Choose your Google account.\n"
       f"3. On \"Choose an account or brand account\" pick {want['title']} (NOT Minute Mayhem or Never Solved).\n"
       f"4. \"Google hasn't verified this app\": tap Advanced, then Go to … (unsafe). It's your own app.\n"
       f"5. Tick both boxes (view your YouTube account; view YouTube Analytics reports), then Continue.\n"
       f"6. The page says ✅ Signed in. Come back here: I'll confirm the channel.\n\n"
       f"Expected channel: {want['title']} ({want['id']}). Upload login untouched; the sign-in code is "
       f"encrypted and never passes through Telegram.", ("🔐 Sign in with Google", s.url()))
    got = None
    while time.time() - s.created < LIFETIME:
        time.sleep(6)                       # ntfy.sh's free limit refills one request per 5 s
        try:
            got = s.poll()
        except Exception as e:
            print(f"relay: {e}")
        if got:
            break
    if not got:
        tg("⌛ The Analytics sign-in link expired (15 minutes). Nothing was saved. Ask Claude to start it again.")
        sys.exit("expired")
    if got.get("error"):
        tg(f"✋ Google sign-in ended without access ({got['error']}). Nothing was saved.")
        sys.exit("google error")
    tok, missing = s.exchange(got["code"], csec)
    got = None
    print(f"::add-mask::{tok['refresh_token']}")
    print(f"::add-mask::{tok['access_token']}")
    me = channel_of(tok["access_token"])
    if me["id"] != want["id"] or me["id"] in FORBIDDEN:
        tg(f"⛔ That sign-in is {me['title']} ({me['id']}), but the And Then What upload channel is {want['title']} "
           f"({want['id']}). "
           f"Nothing was saved. Ask Claude to start again and pick {want['title']} on the brand-account screen.")
        sys.exit("wrong channel")
    if missing:
        tg(f"✋ Google didn't grant {', '.join(missing)}. Nothing was saved. Start again and tick both boxes.")
        sys.exit("scope missing")
    ok, probe = analytics_probe(tok["access_token"])
    gh_secret(SECRET_NAME, tok["refresh_token"])
    access_token(cid, csec, tok["refresh_token"])          # proves the saved login renews on its own
    tg(f"✅ YouTube Analytics connected (read-only)\nChannel: {me['title']}\nChannel ID: {me['id']} "
       f"(matches the upload login)\nSaved as the GitHub secret {SECRET_NAME}; the upload login was not touched.\n"
       + (f"Analytics check: {probe}\n\nRunning the first real retention report now…" if ok else
          f"⚠️ Analytics API answered: {probe}\nIf it says the API is disabled, open "
          f"https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com , tap Enable, and ask "
          f"Claude to re-run the report."))
    if not ok:
        sys.exit("analytics api not usable yet")
    env = {**os.environ, "ATW_ANALYTICS_REFRESH_TOKEN": tok["refresh_token"]}
    tok = None
    r = subprocess.run([sys.executable, str(HERE / "retention.py"), "--telegram"], env=env)
    sys.exit(r.returncode)


if __name__ == "__main__":
    try:
        main()
    except AuthError as e:
        tg(f"⚠️ Connecting YouTube Analytics failed: {e}\nNothing else was changed.")
        sys.exit(str(e))
