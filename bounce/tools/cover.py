"""The cover: cover.jpg, the YouTube custom thumbnail (and Telegram's preview picture).

Since 2026-12-08 (user: "Remove the 1.5-second static cover completely. Start immediately with an extraordinary
animated scene ... Preserve the thumbnail asset separately") `make` only writes cover.jpg and leaves the video
alone; `--prepend` brings back the old ~1.5 s card in front (described below).

    python bounce/tools/cover.py check <clip_dir>                    the plan's "cover" is valid (make_video check)
    python bounce/tools/cover.py make <clip_dir> [--video out.mp4]   renders the characters (Blender, Cycles, CPU),
                                                                     draws the cover, prepends it to the video
    python bounce/tools/cover.py layout <clip_dir> --chars a.png,b.png --bg frame.png   picture only (no Blender)

plan.json gets one top-level key (written with the script):

    "cover": {"text": "LIES GROW HAIR 😳",                       3-7 words stating the rule, one emoji at most
              "chars": [{"who": "jax", "face": "shock", "pose": "hands_on_head"},     1-3 roles from "cast"
                        {"who": "mia", "face": "smug", "pose": "arms_crossed"}]}

Picture (1080x1920): the hook shot blurred, brightened and saturated behind a yellow/orange burst; the characters
waist-up, big and centred, with a white outline; the text huge (yellow/white, thick black outline) in the top part,
well clear of the bottom where YouTube/TikTok put their buttons and caption. Motion: a slow push-in on the characters
and a pulse on the text, a whoosh + pop, then the story starts at 1.5 s. The video's own frames and sound are not
re-encoded: the cover clip is joined in front with a stream copy and the sound is delayed by 1.5 s.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
ROOT = os.path.dirname(B)
FONT = os.path.join(ROOT, "assets", "fonts", "Montserrat-900.ttf")
FACES = os.path.join(ROOT, "assets", "generated", "faces")
SFX = os.path.join(ROOT, "assets", "sfx")
EMOJI_FONTS = ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", "/usr/share/fonts/noto/NotoColorEmoji.ttf",
               os.environ.get("EMOJI_FONT", "")]
SECONDS = 1.5
FPS = 24
YELLOW, WHITE = (255, 222, 0), (255, 255, 255)
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]+")


# ------------------------------------------------------------------ the plan's "cover"
def poses():
    sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves")]
    import act
    return act.POSES


def spec(plan):
    """The plan's cover, with sensible defaults for anything missing (older videos have none)."""
    c = dict(plan.get("cover") or {})
    cast = plan.get("cast", {})
    if not c.get("chars"):                       # default: the two roles that act the most
        n = {}
        for b in plan.get("beats", []):
            for d in b.get("do", []):
                if d.get("who") in cast:
                    n[d["who"]] = n.get(d["who"], 0) + 1
        top = sorted(cast, key=lambda r: -n.get(r, 0))[:2]
        c["chars"] = [dict(who=r, face=f, pose=p) for r, f, p in zip(top, ("shock", "smug"),
                                                                       ("hands_on_head", "arms_crossed"))]
    if not c.get("text"):                        # default: the rule, from the first line
        first = plan.get("beats", [{}])[0].get("text", "")
        words = re.sub(r"(?i)^in this (town|world),?\s*", "", first).split()[:5]
        c["text"] = " ".join(words).strip(".,!?") + " 😳"
    return c


def problems(plan):
    """What `make_video.py check` reports about the cover."""
    out = []
    c = plan.get("cover")
    if not c:
        return ['no "cover" in plan.json: add {"text": "3-7 WORDS STATING THE RULE 😳", "chars": [{"who", "face", '
                '"pose"}, ...]} (see bounce/tools/cover.py)']
    words = [w for w in EMOJI_RE.sub(" ", c.get("text", "")).split() if w]
    if not 3 <= len(words) <= 7:
        out.append("cover text has %d words (3-7): %r" % (len(words), c.get("text", "")))
    if len(EMOJI_RE.findall(c.get("text", ""))) > 1:
        out.append("cover text: one emoji at most")
    chars = c.get("chars") or []
    if not 1 <= len(chars) <= 3:
        out.append("cover chars: 1-3 characters, got %d" % len(chars))
    P = poses()
    for ch in chars:
        if ch.get("who") not in plan.get("cast", {}):
            out.append("cover char %r is not in the cast" % ch.get("who"))
        if ch.get("face") and not os.path.exists(os.path.join(FACES, ch["face"] + ".png")):
            out.append("cover face %r doesn't exist (assets/generated/faces)" % ch["face"])
        if ch.get("pose") and ch["pose"] not in P:
            out.append("cover pose %r doesn't exist (moves/act.py POSES)" % ch["pose"])
    return out


# ------------------------------------------------------------------ 1. characters (Blender, Cycles on the CPU)
def render_chars(clip, c, work, res=1400, samples=48):
    sys.path.insert(0, HERE)
    import thumb
    plan = json.load(open(os.path.join(clip, "plan.json"), encoding="utf8"))
    n = len(c["chars"])
    specs = {}
    for i, ch in enumerate(c["chars"]):
        # turned a little toward the middle of the picture
        yaw = 0.0 if n == 1 else (14.0 if i < (n - 1) / 2 else (-14.0 if i > (n - 1) / 2 else 0.0))
        specs["c%d" % i] = dict(avatar=plan["cast"][ch["who"]], pose=ch.get("pose") or "neutral",
                                face=ch.get("face") or "shock", yaw=math.radians(yaw))
    st, order = thumb.bake(specs)
    job = dict(mode="render", chars=st, joint_order=order, out=work, res=res, samples=samples, engine="cycles")
    jp = os.path.join(work, "_job.json")
    json.dump(job, open(jp, "w"), indent=1)
    r = subprocess.run([thumb.blender_exe(), "-b", "--python", os.path.join(HERE, "thumb_blender.py"), "--", jp],
                       capture_output=True, text=True)
    if "THUMBS DONE" not in r.stdout:
        print(r.stdout[-3000:], r.stderr[-2000:])
        raise RuntimeError("the character render failed")
    return [os.path.join(work, "c%d_close.png" % i) for i in range(n)]


# ------------------------------------------------------------------ 2. the picture
def _emoji_img(ch, size):
    from PIL import Image, ImageDraw, ImageFont
    for f in EMOJI_FONTS:
        if f and os.path.exists(f):
            try:
                font = ImageFont.truetype(f, 109)          # Noto Color Emoji is a bitmap font: 109 px only
            except OSError:
                continue
            im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((10, 10), ch, font=font, embedded_color=True)
            bb = im.getbbox()
            if not bb:
                return None
            im = im.crop(bb)
            return im.resize((round(im.width * size / im.height), size), Image.LANCZOS)
    return None


def _lines(words, font, maxw, draw):
    """Best split into 1-3 lines: the narrowest widest line."""
    best = None
    n = len(words)
    for k in range(1, min(3, n) + 1):
        import itertools
        for cuts in itertools.combinations(range(1, n), k - 1):
            parts = [words[a:b] for a, b in zip((0,) + cuts, cuts + (n,))]
            w = max(draw.textlength(" ".join(p), font=font) for p in parts)
            score = (w > maxw, k if w <= maxw else 0, w)
            if best is None or score < best[0]:
                best = (score, [" ".join(p) for p in parts], w)
    return best[1], best[2]


def text_layer(text, W, H):
    """Transparent W x H layer with the cover text, auto-sized, in the top part of the frame."""
    from PIL import Image, ImageDraw, ImageFont
    emo = "".join(EMOJI_RE.findall(text)).replace("‍", "").replace("️", "")
    words = EMOJI_RE.sub(" ", text).upper().split()
    s = W / 1080.0
    maxw, maxh = 960 * s, 560 * s
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    for size in range(int(200 * s), int(60 * s), -4):
        font = ImageFont.truetype(FONT, size)
        lines, w = _lines(words, font, maxw - (size * 1.1 if emo else 0), d)
        lh = size * 1.02
        if w + (size * 1.1 if emo else 0) <= maxw and lh * len(lines) <= maxh:
            break
    stroke = max(4, round(size * 0.13))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dl, ds = ImageDraw.Draw(lay), ImageDraw.Draw(shadow)
    top = 200 * s                                  # under the Shorts top bar
    eimg = _emoji_img(emo[0], round(size * 0.95)) if emo else None
    for i, line in enumerate(lines):
        lw = d.textlength(line, font=font) + (size * 1.1 if (eimg and i == len(lines) - 1) else 0)
        x, y = (W - lw) / 2, top + i * lh
        col = WHITE if i % 2 == 0 else YELLOW
        if len(lines) == 1:
            col = YELLOW
        off = round(size * 0.07)
        ds.text((x + off, y + off), line, font=font, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        dl.text((x, y), line, font=font, fill=col, stroke_width=stroke, stroke_fill=(0, 0, 0))
        if eimg and i == len(lines) - 1:
            ex = int(x + d.textlength(line, font=font) + size * 0.18)
            lay.alpha_composite(eimg, (ex, int(y + size * 0.12)))
    from PIL import ImageFilter
    shadow = shadow.filter(ImageFilter.GaussianBlur(4 * s))
    out = Image.alpha_composite(shadow, lay)
    return out.rotate(3, resample=Image.BICUBIC, center=(W / 2, top + lh * len(lines) / 2))


def _outline(im, px):
    from PIL import Image, ImageFilter
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(px / 2)).point(lambda v: 255 if v > 12 else 0)
    o = Image.new("RGBA", im.size, (255, 255, 255, 0))
    o.putalpha(a)
    return Image.alpha_composite(o, im)


def chars_layer(pngs, W, H):
    """The characters, trimmed, big and centred (bottoms near the bottom, heads around 40% down)."""
    from PIL import Image
    s = W / 1080.0
    ims = []
    for p in pngs:
        im = Image.open(p).convert("RGBA")
        bb = im.getbbox()
        ims.append(im.crop(bb) if bb else im)
    n = len(ims)
    target_h = {1: 1080, 2: 930, 3: 820}[min(n, 3)] * s
    pad = round(18 * s)
    sized = []
    for i, im in enumerate(ims):
        h = target_h * (1.08 if n == 3 and i == 1 else 1.0)
        im = im.resize((max(1, round(im.width * h / im.height)), round(h)), Image.LANCZOS)
        big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
        big.alpha_composite(im, (pad, pad))
        sized.append(_outline(big, round(14 * s)))
    overlap = 0.14
    total = sum(im.width for im in sized) - overlap * sum(im.width for im in sized[1:])
    k = min(1.0, (W - 40 * s) / total)
    if k < 1:
        sized = [im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS) for im in sized]
        total *= k
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x = (W - total) / 2
    bottom = 1700 * s
    order = list(range(n))
    if n == 3:
        order = [0, 2, 1]                        # the middle one in front
    xs = []
    for im in sized:
        xs.append(x)
        x += im.width * (1 - overlap)
    for i in order:
        im = sized[i]
        lay.alpha_composite(im, (int(xs[i]), int(bottom - im.height)))
    return lay


def background(frame, W, H):
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    if frame and os.path.exists(frame):
        bg = Image.open(frame).convert("RGB").resize((W, H), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(16 * W / 1080))
        bg = ImageEnhance.Color(bg).enhance(1.5)
        bg = ImageEnhance.Brightness(bg).enhance(1.25)
    else:
        bg = Image.new("RGB", (W, H), (70, 150, 255))
    bg = bg.convert("RGBA")
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(rays)
    cx, cy, R = W / 2, H * 0.55, H * 1.2
    for k in range(24):
        a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
        col = (255, 214, 50, 120) if k % 2 == 0 else (255, 140, 30, 95)
        d.polygon([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)), (cx + R * math.cos(a1), cy + R * math.sin(a1))],
                  fill=col)
    bg = Image.alpha_composite(bg, rays)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - W * 0.45, cy - W * 0.45, cx + W * 0.45, cy + W * 0.45], fill=(255, 255, 230, 150))
    return Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(W * 0.08)))


def frames(c, pngs, bg_frame, W, H, outdir):
    """36 frames: frame 0 is the thumbnail (also cover.jpg); then a slow push-in and a text pulse."""
    from PIL import Image
    bg = background(bg_frame, W, H)
    ch = chars_layer(pngs, W, H)
    tx = text_layer(c["text"], W, H)
    n = int(round(SECONDS * FPS))
    os.makedirs(outdir, exist_ok=True)
    first = None
    for i in range(n):
        t = i / max(1, n - 1)
        im = bg.copy()
        zc = 1.0 + 0.06 * (1 - (1 - t) ** 2)                       # characters push in
        cz = ch.resize((round(W * zc), round(H * zc)), Image.BICUBIC)
        im.alpha_composite(cz, (int((W - cz.width) / 2), int(H * 0.55 - H * 0.55 * zc)))
        zt = 1.0 + 0.05 * math.sin(math.pi * min(1.0, t * 2.2))      # text pulses once
        tz = tx.resize((round(W * zt), round(H * zt)), Image.BICUBIC)
        im.alpha_composite(tz, (int((W - tz.width) / 2), int(H * 0.2 - H * 0.2 * zt)))
        im = im.convert("RGB")
        im.save(os.path.join(outdir, "%04d.png" % (i + 1)))
        if i == 0:
            first = im
    return first


# ------------------------------------------------------------------ 3. join it in front of the video
def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,time_base,r_frame_rate", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["streams"][0]


def cover_audio(path):
    """A whoosh + a pop, then silence, SECONDS long, 48 kHz stereo."""
    ins, filt, k = [], [], 0
    for name, delay, gain in (("whoosh_1.wav", 0, 0.7), ("ui_pop_2.wav", 60, 0.8)):
        p = os.path.join(SFX, name)
        if os.path.exists(p):
            ins += ["-i", p]
            filt.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo,volume=%.2f,adelay=%d|%d[a%d]"
                        % (k, gain, delay, delay, k))
            k += 1
    if k == 0:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-t", str(SECONDS), path], check=True)
        return
    mix = "".join("[a%d]" % i for i in range(k)) + "amix=inputs=%d:normalize=0,apad,atrim=0:%s[out]" % (k, SECONDS)
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(filt) + ";" + mix,
                    "-map", "[out]", "-ar", "48000", "-ac", "2", path], check=True)


def prepend(video, fdir, out, work, audio=None):
    """cover frames + video -> out. Video frames are stream-copied; the sound is the cover sound + the original."""
    v = probe(video)
    fps = v["r_frame_rate"]
    ts = v["time_base"].split("/")[1]
    cv = os.path.join(work, "cover_v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", fps, "-i", os.path.join(fdir, "%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
                    "-video_track_timescale", ts, cv], check=True)
    body = os.path.join(work, "body_v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-map", "0:v:0", "-c", "copy", body], check=True)
    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("file '%s'\nfile '%s'\n" % (cv, body))
    joined = os.path.join(work, "joined_v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined],
                   check=True)
    ca = os.path.join(work, "cover_a.wav")
    cover_audio(ca)
    src_a = audio or video                        # the lossless mix when we have it
    allw = os.path.join(work, "all_a.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ca, "-i", src_a, "-filter_complex",
                    "[1:a:0]aresample=48000,aformat=channel_layouts=stereo[b];[0:a][b]concat=n=2:v=0:a=1[out]",
                    "-map", "[out]", allw], check=True)
    tmp = out + ".part.mp4"
    vdur = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
                           "-of", "csv=p=0", joined], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", joined, "-i", allw, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-t", vdur,
                    "-movflags", "+faststart", tmp], check=True)   # every frame kept; the sound padded to match
    os.replace(tmp, out)


def grab(video, t, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", video, "-frames:v", "1", path], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["check", "make", "layout"])
    ap.add_argument("clip")
    ap.add_argument("--video", help="the finished video (default <clip>/out.mp4); it is replaced in place")
    ap.add_argument("--out", help="where the video with the cover goes (default: --video)")
    ap.add_argument("--chars", help="layout: comma list of character PNGs")
    ap.add_argument("--bg", help="layout: background frame")
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--prepend", action="store_true", help="also join the ~1.5 s cover in front of the video (the "
                    "old way; off since 2026-12-08: videos start on the hook from frame 0)")
    a = ap.parse_args()
    plan = json.load(open(os.path.join(a.clip, "plan.json"), encoding="utf8"))
    if a.mode == "check":
        p = problems(plan)
        for x in p:
            print("COVER:", x)
        sys.exit(1 if p else 0)
    c = spec(plan)
    print("cover: %r with %s" % (c["text"], ", ".join("%s (%s, %s)" % (x["who"], x.get("face"), x.get("pose"))
                                                       for x in c["chars"])))
    work = tempfile.mkdtemp(prefix="cover_")
    try:
        if a.mode == "layout":
            first = frames(c, a.chars.split(","), a.bg, 1080, 1920, os.path.join(work, "f"))
            first.save(os.path.join(a.clip, "cover.jpg"), quality=92)
            print("wrote", os.path.join(a.clip, "cover.jpg"))
            return
        video = a.video or os.path.join(a.clip, "out.mp4")
        out = a.out or video
        v = probe(video)
        W, H = int(v["width"]), int(v["height"])
        bgf = os.path.join(work, "bg.png")
        grab(video, 0.6, bgf)                     # the hook shot
        pngs = render_chars(a.clip, c, work, samples=a.samples)
        first = frames(c, pngs, bgf, W, H, os.path.join(work, "f"))
        jpg = os.path.join(a.clip, "cover.jpg")
        big = first if W >= 1080 else first.resize((1080, 1920))
        for q in (92, 85, 75):                    # YouTube thumbnails: 2 MB max
            big.save(jpg, quality=q)
            if os.path.getsize(jpg) < 1_900_000:
                break
        if not a.prepend:                         # user, 2026-12-08: no static card; the hook starts at frame 0
            print("thumbnail -> %s (video unchanged: it starts on the hook)" % jpg)
            return
        fa = os.path.join(a.clip, "audio", "final_audio.wav")
        prepend(video, os.path.join(work, "f"), out, work, audio=fa if os.path.exists(fa) else None)
        print("cover added: %.1f s in front -> %s, thumbnail -> %s" % (SECONDS, out, jpg))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
