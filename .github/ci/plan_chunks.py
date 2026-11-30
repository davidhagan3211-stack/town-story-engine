"""Split a clip's frames into equal chunks for parallel cloud rendering.

    python .github/ci/plan_chunks.py <clip_dir> <runners> <chunks_per_runner>

Writes <clip_dir>/ci_plan.json and prints the GitHub Actions matrix (a JSON list of runner indexes).
A chunk is a list of pieces [segment, first_frame, last_frame] (1-based, inside the segment), so one long segment
can be shared by several runners and one runner can finish one segment and start the next.
"""
import importlib.util
import json
import math
import os
import sys

MIN_PIECE = 6   # never start a Blender process for fewer frames than this (startup costs ~ several frames)

clip, runners, per = sys.argv[1], max(1, int(sys.argv[2])), max(1, int(sys.argv[3]))
spec = importlib.util.spec_from_file_location("story", os.path.join(clip, "story.py"))
story = importlib.util.module_from_spec(spec)
spec.loader.exec_module(story)

segs = []
for i, s in enumerate(story.SEGMENTS):
    f0, f1 = story.frames_of(s[1], s[2])
    segs.append((i, f1 - f0))
total = sum(n for _, n in segs)
n_chunks = max(1, min(runners * per, total // (2 * MIN_PIECE)))
size = math.ceil(total / n_chunks)

chunks, cur, room = [], [], size
for i, n in segs:
    a = 1
    while a <= n:
        left = n - a + 1
        if cur and room < MIN_PIECE and left > room:      # tiny head piece: close this chunk a little early
            chunks.append(cur)
            cur, room = [], size
        take = min(room, left)
        if 0 < left - take < MIN_PIECE:                      # tiny tail piece: keep it in this chunk
            take = left
        cur.append([i, a, a + take - 1])
        a += take
        room -= take
        if room <= 0:
            chunks.append(cur)
            cur, room = [], size
if cur:
    chunks.append(cur)

R = min(runners, len(chunks))
plan = {"fps": story.FPS, "total_frames": total,
        "segments": {str(i): n for i, n in segs},
        "runners": [chunks[k::R] for k in range(R)]}
json.dump(plan, open(os.path.join(clip, "ci_plan.json"), "w"), indent=1)
loads = [sum(b - a + 1 for ch in r for _, a, b in ch) for r in plan["runners"]]
print("%d frames in %d segments -> %d runners, frames per runner %d-%d" %
      (total, len(segs), R, min(loads), max(loads)), file=sys.stderr)
print(json.dumps(list(range(R))))
