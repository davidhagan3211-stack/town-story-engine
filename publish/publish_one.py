"""Uploads ONE approved, finished video named in publish/request.json. Never makes videos. Refuses any channel but @TheTownRules5.

request.json: {"mode": "check" | "upload", "file", "sha256", "title", "description", "tags", "publish_at" (UTC, optional)}
"""
import hashlib, json, os, sys, urllib.error, urllib.parse, urllib.request
HANDLE = "@thetownrules5"


def call(url, data=None, headers=None, method=None, timeout=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}, method=method), timeout=timeout) as r:
            b = r.read()
            return dict(r.headers), json.loads(b) if b.strip()[:1] == b"{" else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"{url.split('?')[0]} -> HTTP {e.code}: {e.read()[:300]!r}")


q = json.load(open("publish/request.json"))
_, t = call("https://oauth2.googleapis.com/token", urllib.parse.urlencode(dict(client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
            refresh_token=os.environ["YT_REFRESH_TOKEN"], grant_type="refresh_token")).encode())
print("login works; permissions:", t.get("scope"))
A = {"Authorization": "Bearer " + t["access_token"]}
_, c = call("https://www.googleapis.com/youtube/v3/channels?part=snippet,contentDetails&mine=true", headers=A)
ch = c["items"][0]
print("channel:", ch["snippet"]["title"], ch["snippet"].get("customUrl"))
if (ch["snippet"].get("customUrl") or "").lower() != HANDLE:
    sys.exit("STOP: this login belongs to a different channel. Nothing was uploaded.")
_, up = call("https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=25&playlistId=" + ch["contentDetails"]["relatedPlaylists"]["uploads"], headers=A)
have = [i["snippet"]["title"] for i in up.get("items", [])]
print("latest uploads:", *have[:5], sep="\n  ")
if q["title"] in have:
    sys.exit("STOP: a video with this title is already on the channel. Nothing was uploaded.")
b = open(q["file"], "rb").read()
if hashlib.sha256(b).hexdigest() != q["sha256"]:
    sys.exit("STOP: the file is not the approved one. Nothing was uploaded.")
if q["mode"] != "upload":
    sys.exit(print("CHECK ONLY: all good, nothing uploaded."))
st = dict(privacyStatus="public", selfDeclaredMadeForKids=False)
if q.get("publish_at"):
    st.update(privacyStatus="private", publishAt=q["publish_at"])
body = dict(snippet=dict(title=q["title"], description=q["description"], tags=q["tags"], categoryId="24"), status=st)
h, _ = call("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", json.dumps(body).encode(),
            {**A, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(b))})
_, r = call(h.get("Location") or h.get("location"), b, {**A, "Content-Type": "video/mp4"}, "PUT", 900)
print("UPLOADED https://youtube.com/shorts/" + r["id"], r.get("status"))
