---
description: Idea -> script -> plan.json -> check -> cloud render (GitHub Actions) -> finished/<name>.mp4
argument-hint: "[idea, e.g. \"in this town, every lie makes your shoes heavier\"]  (blank = pitch 3 ideas)"
---

# /new-short: one Short, start to finish, rendered in the cloud

The user's idea: **$ARGUMENTS**

This computer is a Chromebook with 2.7 GB RAM: **never install or run Blender here**, and never run
`make_video.py preview`, `final` or `demo` locally (they start Blender). Pictures are drawn on GitHub Actions by
`./cloud_render.sh`. Voice and `check` are light and run here, with the repo's own Python: `.venv/bin/python`.

Keep the user posted in one short line per step ("Writing the script...", "Staging the shots...", "Rendering in the
cloud, about 40 minutes..."). Don't show JSON unless asked.

## 0. Ready?

- `test -x .venv/bin/python || (python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt)`
- `~/.local/bin/gh auth status` must be logged in to github.com. If not, ask the user to run `! gh auth login`.

## 1. The idea

- **An idea was given above:** use it. Turn it into an "In this town, ..." rule if it isn't one yet.
- **Blank:** pitch **3** ideas using the `town-story-scripts` skill (its idea section and scorecard). Make them
  fresh: list `videos/` and `finished/` and don't repeat a premise or hook action already used there. Skip the
  stock ideas every user of the engine gets (spelling bee turns you into a bug, last kid out is locked in school,
  sneaking a cookie makes you float away). Ask the user to pick one (one question, the 3 ideas as options), then go on.
- Folder name: short, lowercase, underscores (`heavy_shoes`). It must not already exist in `videos/`.

## 2. The script (`town-story-scripts` skill)

Length **60 s (~270 words, count them)** unless the user asked for another length. A 60 s final takes ~41 min
to render; it grows about in line with the length.

The story rules (from `~/video-notes/` and the engine, details in the skill):
- Line 1: **"In this town, ..."**: the rule AND its consequence, 12 words or fewer, visible in the first second.
- **Full circle:** the opening rule sets up the problem and the same rule (or its loophole, revealed mid-story)
  solves it. The last line is a concrete callback that echoes the first line. Never a moral.
- "I" am on the losing end of the rule; someone I care about is in trouble by 15-40 s; things escalate; there's
  a reveal around 75-80%; an action climax won with the loophole.
- Every line names something the engine can show (sets, props, verbs in `bounce/STORY_PIPELINE.md`).

Show the user the title and script as plain text, then carry on (don't wait) unless they told you to stop and ask.

## 3. Stage it: `plan.json`

```
.venv/bin/python make_video.py new <name> --text "<the whole script>"
.venv/bin/python make_video.py cast
```

Follow `make-town-video` skill step 3 exactly: read `bounce/STORY_PIPELINE.md` (whole file), the
`bounce/tools/plan_story.py` docstring and `examples/demo/plan.json` before writing the first plan this session.
Then fill every beat (set, place, do), with these rules:
- **Cuts:** a new shot at least every 3 s (`check` fails anything longer). That is stricter than the "cut every 3-4 s"
  rule from the video notes, so it meets both. Change the set or the shot size/angle often so cuts are visible.
- **Hook:** beat 1 is this premise's own big action from frame 1, not a default run at the camera.
- **Full circle on screen:** the last beat goes back to the first beat's place/set and shows the callback.
- Every object, place and action a line names is on screen.

- **Cover:** add a top-level `"cover"`: `{"text": "LIES GROW HAIR 😳", "chars": [{"who": "jax", "face": "shock",
  "pose": "hands_on_head"}]}`. Text = the rule in 3-7 ALL-CAPS words + one emoji; 1-3 main characters with a face
  (`assets/generated/faces`) and pose (`POSES` in `bounce/moves/act.py`). The cloud turns it into the first ~1.5 s of
  the video and `finished/<name>_cover.jpg` (STORY_PIPELINE section 0, "cover").

## 4. Voice and check (repeat until 0 problems)

```
.venv/bin/python make_video.py voice <name> --target 60      # 92 s here; makes audio/vo_raw.mp3 + timings.json
.venv/bin/python make_video.py check <name>
```

Fix **every** problem in plan.json (STORY_PIPELINE section 5 explains each tag) and re-run `check` until it
prints `0 problem(s)`. Re-run `voice --redo` only if the script text changed. The cloud runs the same check and
stops if it isn't clean.

## 5. Render in the cloud

Tell the user: "Rendering in the cloud: about 40 minutes for 60 seconds. I'll tell you when it's done."

```
./cloud_render.sh <name> final
```

Run it **in the background** and wait for it to finish (don't poll). It copies script.txt, plan.json, story.py
and the voice to `videos/<name>/`, commits and pushes, starts the `render` workflow with the local voice length
(so the cloud's timings match the check), waits, and saves **`~/town-shorts/finished/<name>.mp4`**.

If it fails: `gh run view <id> -R davidhagan3211-stack/town-story-engine --log-failed | tail -60`. Fix the cause,
then run `./cloud_render.sh <name> final` again.

## 6. Look at it, then hand it over

- Pull a few frames and look at them (hook, middle, ending):
  `ffmpeg -v error -ss <t> -i finished/<name>.mp4 -frames:v 1 -vf scale=540:960 <scratchpad>/f<t>.jpg`
  Check: right place for each line, faces visible, nobody tiny or cut off, captions on, the ending echoes the start.
- If a shot is wrong: fix plan.json, `check`, and render again (another ~40 min). Tell the user first.
- Done: give the path `~/town-shorts/finished/<name>.mp4` (1080x1920, ready for Shorts/TikTok), say what you
  checked, and that you can't hear it: ask them to listen to the voice and music.
