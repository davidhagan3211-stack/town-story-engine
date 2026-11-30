"""Split a clip's frames into small pieces and deal them out to the cloud render runners.

    python .github/ci/plan_chunks.py <clip_dir> <runners> <workers_per_runner> [--piece 12]

Some shots cost twice as much per frame as others (more characters, more props), so giving each runner one
stretch of the video leaves some runners finishing at 25 minutes and others at 55. Instead every segment is cut
into pieces of about --piece frames and the pieces are dealt out at random (balanced by frame count): each runner gets
a slice of every part of the video, so the heavy shots are shared out evenly. On a runner, <workers_per_runner>
Blender processes pull pieces from one queue.

Writes <clip_dir>/ci_plan.json and prints the GitHub Actions matrix (a JSON list of runner indexes).
A piece is [segment, first_frame, last_frame] (1-based, inside the segment).
"""
import argparse
import importlib.util
import json
import os
import random
import sys

MIN_PIECE = 6   # never start a Blender process for fewer frames than this (startup costs a few frames' worth)

ap = argparse.ArgumentParser()
ap.add_argument("clip")
ap.add_argument("runners", type=int)
ap.add_argument("workers", type=int)
ap.add_argument("--piece", type=int, default=12)
a = ap.parse_args()
piece_len = max(MIN_PIECE, a.piece)

spec = importlib.util.spec_from_file_location("story", os.path.join(a.clip, "story.py"))
story = importlib.util.module_from_spec(spec)
spec.loader.exec_module(story)

segs, pieces = [], []
for i, s in enumerate(story.SEGMENTS):
    f0, f1 = story.frames_of(s[1], s[2])
    n = f1 - f0
    segs.append((i, n))
    k = max(1, round(n / piece_len))                 # k near-equal pieces in this segment
    start = 1
    for j in range(k):
        size = n // k + (1 if j < n % k else 0)
        if size:
            pieces.append([i, start, start + size - 1])
            start += size
total = sum(n for _, n in segs)

R = max(1, min(a.runners, len(pieces)))
# shuffle (fixed seed, so a re-run splits the same way) then always give the next piece to the runner with the
# fewest frames: every runner gets a random spread of the whole video, and no two runners line up with a pattern
# that repeats in the video (dealing every 15th piece gave the same heavy shots to the same runners)
random.Random(7).shuffle(pieces)
runners, loads = [[] for _ in range(R)], [0] * R
for p in sorted(pieces, key=lambda p: p[1] - p[2]):    # biggest first (stable, so the shuffle still decides ties)
    k = loads.index(min(loads))
    runners[k].append(p)
    loads[k] += p[2] - p[1] + 1
plan = {"fps": story.FPS, "total_frames": total, "workers": max(1, a.workers),
        "segments": {str(i): n for i, n in segs}, "runners": runners}
json.dump(plan, open(os.path.join(a.clip, "ci_plan.json"), "w"), indent=1)
loads = [sum(c - b + 1 for _, b, c in r) for r in runners]
print("%d frames in %d segments -> %d pieces on %d runners, frames per runner %d-%d" %
      (total, len(segs), len(pieces), R, min(loads), max(loads)), file=sys.stderr)
print(json.dumps(list(range(R))))
