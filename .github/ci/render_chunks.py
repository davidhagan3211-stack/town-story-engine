"""Render this runner's share of a clip (see plan_chunks.py). plan["workers"] Blender processes pull pieces from one queue.

    python .github/ci/render_chunks.py <clip_dir> <runner_index> --res 720x1280 --samples 12 [--quality final]

Frames land in <clip_dir>/segs/<segment>/frames/NNNN.png (same names story_render.py expects) plus
segs/<segment>/bake.json, and timing goes to <clip_dir>/segs/timing_<runner>.json.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ap = argparse.ArgumentParser()
ap.add_argument("clip")
ap.add_argument("runner", type=int)
ap.add_argument("--res", required=True)
ap.add_argument("--samples", required=True)
ap.add_argument("--quality", default=None)
a = ap.parse_args()
clip = os.path.abspath(a.clip)
plan = json.load(open(os.path.join(clip, "ci_plan.json")))
pieces = plan["runners"][a.runner]
workers = min(plan.get("workers", 2), len(pieces))


def piece(seg, f0, f1):
    out = os.path.join(clip, "parts", "%d_%d" % (seg, f0))
    cmd = [sys.executable, os.path.join(ROOT, "bounce", "run.py"), os.path.join(clip, "story.py"),
           "--fps", str(plan["fps"]), "--res", a.res, "--samples", str(a.samples), "--sheet-only",
           "--frames", "%d-%d" % (f0, f1), "--out", out]
    if a.quality:
        cmd += ["--quality", a.quality]
    t = time.time()
    r = subprocess.run(cmd, env=dict(os.environ, SEG=str(seg)), capture_output=True, text=True)
    secs = time.time() - t
    want = ["%04d.png" % f for f in range(f0, f1 + 1)]
    got = [w for w in want if os.path.exists(os.path.join(out, "frames", w))]
    if "done ->" not in r.stdout or len(got) != len(want):
        print("segment %d frames %d-%d FAILED (%d/%d frames)\n%s\n%s" %
              (seg, f0, f1, len(got), len(want), r.stdout[-3000:], r.stderr[-3000:]), flush=True)
        return None
    dst = os.path.join(clip, "segs", str(seg), "frames")
    os.makedirs(dst, exist_ok=True)
    for w in want:
        shutil.move(os.path.join(out, "frames", w), os.path.join(dst, w))
    shutil.copyfile(os.path.join(out, "bake.json"), os.path.join(clip, "segs", str(seg), "bake.json"))
    print("segment %d frames %d-%d ok: %d frames in %.0f s (%.1f s/frame for this process)" %
          (seg, f0, f1, len(want), secs, secs / len(want)), flush=True)
    return len(want)


t0 = time.time()
with ThreadPoolExecutor(workers) as ex:      # the pool is the queue: a free worker takes the next piece
    results = list(ex.map(lambda p: piece(*p), pieces))
wall = time.time() - t0
frames = sum(r or 0 for r in results)
os.makedirs(os.path.join(clip, "segs"), exist_ok=True)
cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?")
json.dump({"cpu": cpu, "runner": a.runner, "frames": frames, "seconds": round(wall, 1), "pieces": len(pieces), "workers": workers},
          open(os.path.join(clip, "segs", "timing_%d.json" % a.runner), "w"))
print("runner %d: %d frames in %.0f s = %.1f s/frame" % (a.runner, frames, wall, wall / max(1, frames)))
shutil.rmtree(os.path.join(clip, "parts"), ignore_errors=True)
if any(r is None for r in results):
    sys.exit(1)
