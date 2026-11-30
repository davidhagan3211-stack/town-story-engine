"""Check every segment has all its frames, then upscale them in place (Lanczos) before captions are drawn.

    python .github/ci/upscale_frames.py <clip_dir> [--to 1080x1920]

Captions are sized from the frame width, so upscaling first keeps the text sharp at full size.
"""
import argparse
import glob
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("clip")
ap.add_argument("--to", default=None)
a = ap.parse_args()
plan = json.load(open(os.path.join(a.clip, "ci_plan.json")))

bad = 0
files = []
for seg, n in plan["segments"].items():
    have = sorted(glob.glob(os.path.join(a.clip, "segs", seg, "frames", "*.png")))
    if len(have) != n or not os.path.exists(os.path.join(a.clip, "segs", seg, "bake.json")):
        print("segment %s: %d of %d frames (or bake.json missing)" % (seg, len(have), n))
        bad += 1
    files += have
if bad:
    sys.exit("%d segment(s) incomplete: a render runner failed" % bad)
print("all %d frames present" % len(files))

if a.to:
    W, H = (int(v) for v in a.to.split("x"))

    def up(f):
        im = Image.open(f)
        if im.size != (W, H):
            im.convert("RGB").resize((W, H), Image.LANCZOS).save(f, compress_level=1)

    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        list(ex.map(up, files))
    print("upscaled to %dx%d" % (W, H))
