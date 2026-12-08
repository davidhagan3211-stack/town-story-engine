## Phase: final (same session: you already read the guides and wrote the draft)

An independent critic, who did not write this video, reviewed your draft of `{name}`. Its review:

```json
{review}
```

Apply **every** fix. If the total is under 80 the draft was not good enough: rework it properly (new hook, new
complication, new ending if it called them weak), not cosmetically. Keep `"standard": 2`, the camera rules and every
rule from the guides you read. If you rewrite lines, write the new script to `bounce/clips/{name}/script.txt` and keep
plan.json's beat texts identical to it.

Then, as the first prompt said: `python make_video.py voice {name} --target 60`, `python make_video.py check {name}`
until `0 problem(s)` (re-voice only if you change the script after voicing: each voice costs credits), the cover in
plan.json, and `bounce/clips/{name}/meta.json`. End with the line `DONE {name}` (or `FAILED: <one-line reason>`).
