"""Job 4 of the daily-short bot: YouTube (public) + TikTok drafts, log the idea, send the links on Telegram.

    python bot/publish.py --video out.mp4 --idea bot_out/idea.json --meta videos/<name>/meta.json

Secrets (env): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET,
TIKTOK_REFRESH_TOKEN, GH_SECRETS_TOKEN (to save TikTok's renewed login), TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.
One platform failing doesn't stop the other. Exits 1 only if both fail.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
YT_PRIVACY = "public"           # the user's choice 2026-12-01: every video goes up public on And Then What
YT_CATEGORY = "24"              # Entertainment
YT_MADE_FOR_KIDS = False        # YouTube's "made for kids" setting: change if your channel is made for kids
TIKTOK_API = "https://open.tiktokapis.com/v2"


def http(url, data=None, headers=None, method=None, timeout=60):
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, dict(r.headers), (json.loads(body) if body.strip()[:1] in (b"{", b"[") else body)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method or ('POST' if data else 'GET')} {url.split('?')[0]} -> HTTP {e.code}: "
                           f"{e.read()[:300]!r}") from None


# ---- YouTube -------------------------------------------------------------------------------------------
def youtube(video, meta, idea):
    _, _, tok = http("https://oauth2.googleapis.com/token", {
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    auth = {"Authorization": f"Bearer {tok['access_token']}"}
    rule = re.split(r"(?<=[.!?])\s", idea["first_line"].strip())[0].rstrip(".!?")
    title = (meta.get("youtube_title") or rule or idea.get("title") or idea["name"]).strip()[:100]
    body = {"snippet": {"title": title,
                        "description": meta.get("youtube_description") or f"{idea['first_line']}\n\n#roblox #shorts",
                        "tags": meta.get("youtube_tags", [])[:15], "categoryId": YT_CATEGORY},
            "status": {"privacyStatus": YT_PRIVACY, "selfDeclaredMadeForKids": YT_MADE_FOR_KIDS}}
    size = video.stat().st_size
    _, h, _ = http("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                   json.dumps(body).encode(), {**auth, "Content-Type": "application/json; charset=UTF-8",
                                               "X-Upload-Content-Type": "video/mp4",
                                               "X-Upload-Content-Length": str(size)})
    upload_url = h.get("Location") or h.get("location")
    _, _, res = http(upload_url, video.read_bytes(), {**auth, "Content-Type": "video/mp4"}, "PUT", timeout=900)
    return f"https://youtube.com/shorts/{res['id']}", youtube_thumbnail(res["id"], video.parent / "cover.jpg", auth)


def youtube_thumbnail(video_id, jpg, auth):
    """The cover as the custom thumbnail. Needs a verified channel (phone check); a refusal doesn't fail the upload."""
    if not jpg.exists():
        return "no cover.jpg (the cover step failed), so YouTube picks the thumbnail"
    try:
        http(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&uploadType=media",
             jpg.read_bytes(), {**auth, "Content-Type": "image/jpeg"}, "POST", timeout=120)
        return "custom thumbnail set"
    except RuntimeError as e:
        print("thumbnail not set:", e)
        why = str(e)
        if "403" in why:
            return ("thumbnail NOT set: YouTube only allows custom thumbnails on verified channels "
                    "(youtube.com/verify, a phone check), then it works on the next video")
        return "thumbnail NOT set: " + why[:150]


# ---- TikTok (drafts: the video lands in the TikTok app's inbox; you add the caption and post) -----------
def tiktok_token():
    old = os.environ["TIKTOK_REFRESH_TOKEN"]
    _, _, t = http(f"{TIKTOK_API}/oauth/token/", {
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": old},
        {"Content-Type": "application/x-www-form-urlencoded"})
    if "access_token" not in t:
        raise RuntimeError(f"TikTok login refresh failed: {t.get('error')} {t.get('error_description')}")
    new = t.get("refresh_token")
    if new and new != old:   # TikTok handed out a new login key: save it, or the next run can't log in
        if not os.environ.get("GH_SECRETS_TOKEN"):
            raise RuntimeError("TikTok renewed its login but GH_SECRETS_TOKEN is missing, so it can't be saved")
        subprocess.run(["gh", "secret", "set", "TIKTOK_REFRESH_TOKEN", "-R", os.environ["GITHUB_REPOSITORY"]],
                       input=new, text=True, check=True,
                       env={**os.environ, "GH_TOKEN": os.environ["GH_SECRETS_TOKEN"]})
        print("TikTok login renewed and saved")
    return t["access_token"]


def tiktok(video):
    auth = {"Authorization": f"Bearer {tiktok_token()}", "Content-Type": "application/json; charset=UTF-8"}

    def call(path, body):
        _, _, d = http(f"{TIKTOK_API}{path}", json.dumps(body).encode(), auth)
        if d.get("error", {}).get("code", "ok") != "ok":
            raise RuntimeError(f"TikTok {path}: {d['error'].get('code')} - {d['error'].get('message')}")
        return d.get("data", {})

    size = video.stat().st_size
    chunk = size if size <= 64 * 1024 * 1024 else 64 * 1024 * 1024
    count = max(1, size // chunk)           # TikTok: the last chunk takes the remainder
    d = call("/post/publish/inbox/video/init/", {"source_info": {
        "source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}})
    with video.open("rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            http(d["upload_url"], f.read(end - start + 1), {"Content-Type": "video/mp4",
                 "Content-Range": f"bytes {start}-{end}/{size}"}, "PUT", timeout=900)
    status = "PROCESSING"
    for _ in range(60):
        s = call("/post/publish/status/fetch/", {"publish_id": d["publish_id"]})
        status = s.get("status", "UNKNOWN")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            break
        if status == "FAILED":
            raise RuntimeError(f"TikTok rejected the video: {s.get('fail_reason')}")
        time.sleep(5)
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--idea", required=True)
    ap.add_argument("--meta", required=True)
    a = ap.parse_args()
    video, idea = Path(a.video), json.loads(Path(a.idea).read_text())
    meta = json.loads(Path(a.meta).read_text()) if Path(a.meta).exists() else {}
    title = meta.get("title") or idea.get("title") or idea["name"]

    results = {}
    for name, fn in (("YouTube", lambda: youtube(video, meta, idea)), ("TikTok", lambda: tiktok(video))):
        try:
            results[name] = (True, fn())
        except Exception as e:  # noqa: BLE001 - report and carry on with the other platform
            traceback.print_exc()
            results[name] = (False, str(e)[:300])

    yt_ok, yt = results["YouTube"]
    yt, thumb = yt if yt_ok else (yt, "")
    sent = None
    if yt_ok:                       # the MP4 itself on Telegram (iPhone-safe copy under 30 MB); never fails the upload
        import videos
        sent = videos.deliver(idea["name"], video, yt, title, ROOT / "bot_out" / "tg")
    tt_ok, tt = results["TikTok"]
    run = f"{os.environ.get('GITHUB_SERVER_URL', '')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/" \
          f"{os.environ.get('GITHUB_RUN_ID', '')}"
    links = "; ".join(x for x in (yt if yt_ok else "", "TikTok draft" if tt_ok else "") if x) or "upload failed"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    with (ROOT / "used_ideas.txt").open("a") as f:
        f.write(f"{stamp} | {idea['name']} | {idea['first_line']} | {idea.get('seeds', '-')} | {links}\n")

    msg = [f"🎉 \"{title}\" is done!\n"]
    msg.append(f"▶️ YouTube ({YT_PRIVACY}): {yt}\n🖼️ {thumb}" if yt_ok else f"❌ YouTube upload failed: {yt}")
    if tt_ok:
        msg.append("📱 TikTok: it's in your TikTok inbox as a draft. Open TikTok, tap the notification, "
                   "paste this caption and post (tip: on the post screen, tap the cover and pick the most dramatic "
                   "frame; the video now starts straight on the hook):\n\n" + meta.get("tiktok_caption", idea["first_line"]))
    else:
        msg.append(f"❌ TikTok draft failed: {tt}")
    rv = meta.get("review") or {}
    if rv.get("final") is not None:              # creative standard 2: the independent critic's score
        msg.append(f"\n🧐 Critic: {rv['final']}/100" + (f" (draft {rv['draft']})" if rv.get("draft") is not None
                                                      else "") + (f": {rv['verdict']}" if rv.get("verdict") else ""))
    cu = meta.get("claude") or {}
    if cu.get("turns"):                          # how much of the Claude plan this video's writing used
        msg.append(f"🧠 Claude: {len(cu.get('passes', []))} passes, {cu['turns']} turns, {cu['minutes']} min, "
                   f"{cu['tokens'] / 1e6:.1f} M tokens (≈${cu['cost_equiv_usd']} at API prices; your plan, no bill)")
    used = Path(a.meta).parent / "audio" / "voice_used.txt"
    if used.exists() and not used.read_text().startswith("elevenlabs"):
        msg.append("\n🗣️ Heads up: ElevenLabs didn't work this time (out of credits?), so Brian narrated this one.")
    if sent and sent.get("sent"):
        msg.append(f"\n📥 The MP4 is above ({sent['mb']} MB, {videos.runtime(sent['duration'])}, iPhone-ready). "
                   f"Cost: {sent['cost']}. /videos lists earlier ones.")
    elif sent:
        msg.append(f"\n⚠️ Couldn't send the MP4 here ({sent.get('error', '')[:120]}); /videos tries again later.")
    msg.append(f"\nThe full-quality file is also in the run for 30 days: {run}")
    tg.send("\n".join(msg))
    sys.exit(0 if (yt_ok or tt_ok) else 1)


if __name__ == "__main__":
    main()
