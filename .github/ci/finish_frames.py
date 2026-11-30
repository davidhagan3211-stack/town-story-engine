"""Finish this runner's frames right after rendering: upscale, colour grade, burn in the word captions.

    python .github/ci/finish_frames.py <clip_dir> [--to 1080x1920] [--grade vivid]

Every frame is independent, so doing this on the 15 render runners (instead of on the one assemble runner)
turns ~20 minutes of single-machine work into ~1 minute. Assemble then runs story_render.py with
--grade none --no-captions and only joins, mixes the sound and encodes. Does the same steps, in the same order, as
story_render.py's post pass (grade -> captions), on frames in segs/<segment>/frames/NNNN.png (NNNN = frame inside
the segment, 1-based).
"""
import argparse
import glob
import importlib.util
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "bounce", "tools"))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import grade  # noqa: E402
import post  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("clip")
ap.add_argument("--to", default=None)
ap.add_argument("--grade", default="vivid")
a = ap.parse_args()
clip = os.path.abspath(a.clip)

spec = importlib.util.spec_from_file_location("story", os.path.join(clip, "story.py"))
story = importlib.util.module_from_spec(spec)
spec.loader.exec_module(story)
FPS = story.FPS

# word captions, built exactly like story_render.py does
tm = json.load(open(os.path.join(clip, "timings.json")))
words, times = tm["words"], tm["times"]
cp = os.path.join(clip, "captions.json")
if os.path.exists(cp):
    c = json.load(open(cp, encoding="utf8"))
    words, times = c["words"], c["times"]
CAPS = []
for k, w in enumerate(words):
    t1 = times[k + 1][0] if k + 1 < len(words) else tm["duration"]
    text = w.strip('".,!?;:¿¡').lower()
    if text:
        CAPS.append([times[k][0], t1, text, "word"])

SIZE = tuple(int(v) for v in a.to.split("x")) if a.to else None


def finish(job):
    path, gframe = job                    # gframe = frame number in the whole video, 1-based
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if SIZE and (im.shape[1], im.shape[0]) != SIZE:
        im = cv2.resize(im, SIZE, interpolation=cv2.INTER_LANCZOS4)
    if a.grade != "none":
        rgb = grade.grade(im[..., ::-1].astype(np.float32) / 255, grade.PRESETS[a.grade])
        im = (rgb[..., ::-1] * 255 + 0.5).clip(0, 255).astype(np.uint8)
    t = (gframe - 1) / FPS
    live = [c for c in CAPS if c[0] <= t + 1e-6 < c[1]]
    if live:
        img = Image.fromarray(im[..., ::-1]).convert("RGBA")
        post._draw_caps(img, live, t, FPS)
        img.convert("RGB").save(path, compress_level=1)
    else:
        cv2.imwrite(path, im, [cv2.IMWRITE_PNG_COMPRESSION, 1])


if __name__ == "__main__":
    jobs = []
    for i, s in enumerate(story.SEGMENTS):
        f0, _ = story.frames_of(s[1], s[2])
        for f in glob.glob(os.path.join(clip, "segs", str(i), "frames", "*.png")):
            jobs.append((f, f0 + int(os.path.basename(f)[:-4])))
    with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
        list(ex.map(finish, jobs, chunksize=4))
    print("finished %d frames (%s, grade %s, captions)" % (len(jobs), "x".join(map(str, SIZE)) if SIZE else "no upscale",
                                                          a.grade))
