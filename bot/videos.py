"""Telegram video delivery (user's request, 2026-12-08): after every public upload the bot sends the MP4 itself
(playable and saveable on the iPhone) with the YouTube link, title, runtime and production cost; /videos re-sends
earlier ones. Purely delivery: production, narration, characters, schedule and publishing are unchanged.

    python bot/videos.py phone IN.mp4 OUT.mp4        iPhone-safe copy under 30 MB (H.264 + AAC, faststart)
    python bot/videos.py deliver NAME VIDEO.mp4 YT_LINK [--title T]   send it + write videos/NAME/published.json
    python bot/videos.py command "/videos [n]"       answer the /videos command

The iPhone copy: H.264 High profile, level 4.1, yuv420p, 30 fps, AAC-LC 128 kb/s, +faststart, "avc1" tag, two-pass
to a size target of 28.5 MB (bots may send 50 MB at most; the user asked for under 30). Long videos that would need
under ~2.3 Mb/s at 1080x1920 are scaled to 720x1280 (sharper at that bitrate). The YouTube upload always gets the
original full-quality file; only Telegram gets this copy.

Where a re-send comes from, in order: the Telegram file_id saved at the first send (instant, as long as Telegram
keeps the file), the 90-day `tg-<name>` artifact, the 30-day `video-<name>` render artifact (re-encoded).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "davidhagan3211-stack/town-story-engine")
TARGET_MB = 28.5
CREDITS_PER_CHAR = 0.44      # what ElevenLabs bills this account per character (CLAUDE.md, measured 2026-12-01)


# ---------------------------------------------------------------- the iPhone copy
def need_ffmpeg():
    """GitHub's ubuntu-24.04 runners no longer ship FFmpeg: install Ubuntu's own package, each try under a hard time
    limit (a plain apt-get hung for 15 minutes on 2026-12-08), with a 60 s wait for the package lock."""
    if shutil.which("ffprobe") and shutil.which("ffmpeg"):
        return
    apt = "sudo DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=60 -o Acquire::http::Timeout=30 "
    for k in range(2):
        print(f"installing FFmpeg (try {k + 1}) ...", flush=True)
        try:
            subprocess.run(apt + "update -qq && " + apt + "install -y -qq --no-install-recommends ffmpeg",
                           shell=True, timeout=360, stdout=subprocess.DEVNULL)
        except subprocess.SubprocessError as e:
            print(f"apt-get gave up: {type(e).__name__}", flush=True)
        if shutil.which("ffprobe") and shutil.which("ffmpeg"):
            break
    if not (shutil.which("ffprobe") and shutil.which("ffmpeg")):
        raise RuntimeError("FFmpeg could not be installed")
    print("FFmpeg ready:", shutil.which("ffmpeg"), flush=True)


def probe(path):
    need_ffmpeg()
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    return {"duration": float(d["format"]["duration"]), "width": v["width"], "height": v["height"],
            "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def phone_copy(src, out, target_mb=TARGET_MB):
    """Re-encode once, always (the render joins the cover and the story by stream copy; a fresh single encode is
    the safest file for the iPhone), sized to fit under target_mb."""
    need_ffmpeg()
    info = probe(src)
    dur = max(info["duration"], 1.0)
    audio_k = 128
    for factor in (1.0, 0.85, 0.7):
        video_k = int((target_mb * 8 * 1024 * 1024 / dur / 1000 - audio_k) * 0.97 * factor)
        video_k = max(400, min(video_k, 8000))
        scale = "scale=1080:1920:flags=lanczos" if video_k >= 2300 else "scale=720:1280:flags=lanczos"
        tmp = Path(tempfile.mkdtemp())
        common = ["-vf", f"{scale},fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                  "-profile:v", "high", "-level:v", "4.1", "-b:v", f"{video_k}k",
                  "-maxrate", f"{int(video_k * 1.5)}k", "-bufsize", f"{video_k * 2}k"]
        log = ["-passlogfile", str(tmp / "pass")]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src)] + common + log +
                       ["-pass", "1", "-an", "-f", "mp4", os.devnull], check=True)
        aud = ["-c:a", "aac", "-b:a", f"{audio_k}k", "-ar", "48000", "-ac", "2"] if info["audio"] else ["-an"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src)] + common + log + ["-pass", "2"] + aud +
                       ["-tag:v", "avc1", "-movflags", "+faststart", str(out)], check=True)
        shutil.rmtree(tmp, ignore_errors=True)
        if Path(out).stat().st_size <= 30 * 1024 * 1024:
            break
    res = probe(out)
    res["mb"] = round(Path(out).stat().st_size / 1024 / 1024, 1)
    return res


def thumb(video, out, cover=None):
    """Telegram's preview picture: <= 320 px, JPEG (the cover when there is one, else frame 0)."""
    need_ffmpeg()
    src = ["-i", str(cover)] if cover and Path(cover).exists() else ["-i", str(video), "-frames:v", "1"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + src + ["-vf", "scale=180:320", "-q:v", "5", str(out)])
    return out if r.returncode == 0 else None


# ---------------------------------------------------------------- facts about a video
def cost(name):
    """Production cost: no cash (GitHub Actions free for this public repo, Claude on the existing plan); ElevenLabs
    credits estimated from the script's characters, or 0 when the free Microsoft voice stood in."""
    d = ROOT / "videos" / name
    used = (d / "audio" / "voice_used.txt").read_text() if (d / "audio" / "voice_used.txt").exists() else ""
    chars = len((d / "script.txt").read_text()) if (d / "script.txt").exists() else 0
    if used.startswith("elevenlabs") and chars:
        return f"$0 cash · ≈{round(chars * CREDITS_PER_CHAR):,} ElevenLabs credits ({chars:,} characters)"
    if used:
        return "$0 cash · 0 ElevenLabs credits (the free Microsoft voice narrated it)"
    return "$0 cash · ElevenLabs credits not recorded"


def runtime(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def caption(rec):
    return (f"🎬 {rec['title']}\n▶️ {rec.get('youtube') or 'YouTube link not recorded'}\n"
            f"⏱️ {runtime(rec['duration'])} · 💷 {rec['cost']}\n"
            f"iPhone: tap and hold the video (or Share) -> Save Video.")


def published_records():
    """Every public upload, newest first: videos/<name>/published.json, plus older uploads from used_ideas.txt."""
    recs = {}
    for p in (ROOT / "videos").glob("*/published.json"):
        try:
            r = json.loads(p.read_text())
            recs[r["name"]] = r
        except (OSError, ValueError, KeyError):
            pass
    used = ROOT / "used_ideas.txt"
    for line in used.read_text().splitlines() if used.exists() else []:
        parts = [x.strip() for x in line.split("|")]
        if len(parts) < 5 or parts[1] in recs:
            continue
        m = re.search(r"https://(?:www\.)?youtube\.com/shorts/[\w-]+", parts[4])
        if m:
            meta = ROOT / "videos" / parts[1] / "meta.json"
            title = ""
            if meta.exists():
                try:
                    title = json.loads(meta.read_text()).get("title", "")
                except ValueError:
                    pass
            recs[parts[1]] = {"name": parts[1], "title": title or parts[2], "youtube": m[0], "at": parts[0]}
    return sorted(recs.values(), key=lambda r: r.get("at", ""), reverse=True)


# ---------------------------------------------------------------- GitHub artifacts
def gh_json(path):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/{path}"], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else {}


def artifact(name):
    """The newest unexpired artifact called `name`: (run id, artifact id) or None."""
    arts = gh_json(f"actions/artifacts?name={name}&per_page=10").get("artifacts", [])
    arts = [a for a in arts if not a.get("expired")]
    return (arts[0]["workflow_run"]["id"], arts[0]["id"]) if arts else None


def fetch(name, into):
    """Download the Telegram copy or, failing that, the original render. Returns (path, is_phone_copy, cover)."""
    for art, phone in ((f"tg-{name}", True), (f"video-{name}", False)):
        a = artifact(art)
        if not a:
            continue
        d = Path(into) / art
        if subprocess.run(["gh", "run", "download", str(a[0]), "-R", REPO, "-n", art, "-D", str(d)]).returncode:
            continue
        mp4 = next(iter(sorted(d.glob("*.mp4"))), None)
        if mp4:
            return mp4, phone, d / "cover.jpg"
    return None, False, None


# ---------------------------------------------------------------- delivery after an upload
def deliver(name, video, youtube, title, out_dir):
    """Called by publish.py after a successful public upload. Never raises: delivery must not fail the upload."""
    rec = {"name": name, "title": title, "youtube": youtube, "cost": cost(name),
           "at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
           "run": os.environ.get("GITHUB_RUN_ID", "")}
    try:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        phone = out_dir / f"{name}.mp4"
        info = phone_copy(video, phone)
        rec.update(duration=round(info["duration"], 1), mb=info["mb"], size=f"{info['width']}x{info['height']}")
        th = thumb(phone, out_dir / f"{name}_thumb.jpg", Path(video).parent / "cover.jpg")
        rec["tg_file_id"] = tg.send_video(phone, caption(rec), info["width"], info["height"], info["duration"], th)
        if (Path(video).parent / "cover.jpg").exists():           # kept with the 90-day tg-<name> artifact
            shutil.copy(Path(video).parent / "cover.jpg", out_dir / "cover.jpg")
        rec["sent"] = True
    except Exception as e:  # noqa: BLE001
        print(f"video delivery failed: {type(e).__name__}: {e}")
        rec["sent"] = False
        rec["error"] = str(e)[:200]
        if "duration" not in rec:
            try:
                rec["duration"] = round(probe(video)["duration"], 1)
            except Exception:  # noqa: BLE001
                rec["duration"] = 0
    (ROOT / "videos" / name).mkdir(parents=True, exist_ok=True)
    (ROOT / "videos" / name / "published.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    return rec


# ---------------------------------------------------------------- /videos
def command(text):
    """Answer '/videos' (the list) or '/videos N' (send number N). Returns the record if a file_id is new."""
    arg = re.sub(r"^/videos?(@\w+)?", "", text.strip(), flags=re.I).strip()
    recs = published_records()[:15]
    if not recs:
        tg.send("No published videos recorded yet.")
        return None
    if not arg:
        lines = ["📼 Your recent videos (newest first). Send /videos 1 (or another number) to get that MP4:"]
        for n, r in enumerate(recs, 1):
            have = ("✅" if r.get("tg_file_id") else
                    "✅" if artifact(f"tg-{r['name']}") or artifact(f"video-{r['name']}") else "❌ file expired")
            lines.append(f"{n}. {r['title'][:60]} ({r.get('at', '')[:10]}) {have}")
        tg.send("\n".join(lines))
        return None
    if not arg.isdigit() or not 1 <= int(arg) <= len(recs):
        tg.send(f"Send /videos 1 to /videos {len(recs)}, or /videos for the list.")
        return None
    r = dict(recs[int(arg) - 1])
    r.setdefault("cost", cost(r["name"]))
    if r.get("tg_file_id"):
        try:
            tg.send_video(r["tg_file_id"], caption(dict(r, duration=r.get("duration", 0))))
            return None
        except Exception as e:  # noqa: BLE001 - Telegram forgot it: fall back to the files
            print(f"file_id resend failed: {e}")
    tg.send(f"Getting \"{r['title'][:60]}\" ready (a minute or two)...")
    with tempfile.TemporaryDirectory() as tmp:
        src, phone, cover = fetch(r["name"], tmp)
        if not src:
            tg.send(f"Sorry, the file for \"{r['title'][:60]}\" has expired (GitHub keeps renders 30 days). "
                    f"It's still on YouTube: {r.get('youtube', '')}")
            return None
        out = Path(tmp) / f"{r['name']}.mp4"
        info = probe(src) if phone else phone_copy(src, out)
        path = src if phone else out
        r.update(duration=round(info["duration"], 1))
        th = thumb(path, Path(tmp) / "thumb.jpg", cover)
        r["tg_file_id"] = tg.send_video(path, caption(r), info["width"], info["height"], info["duration"], th)
    return r


def save_record(r):
    p = ROOT / "videos" / r["name"] / "published.json"
    if p.parent.exists():
        old = json.loads(p.read_text()) if p.exists() else {}
        old.update({k: v for k, v in r.items() if k in ("name", "title", "youtube", "at", "cost", "duration",
                                                        "tg_file_id")})
        p.write_text(json.dumps(old, indent=1, ensure_ascii=False) + "\n")
        return p
    return None


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "phone":
        print(json.dumps(phone_copy(sys.argv[2], sys.argv[3])))
    elif cmd == "command":
        r = command(sys.argv[2])
        if r and save_record(r):
            print(f"saved file_id for {r['name']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
