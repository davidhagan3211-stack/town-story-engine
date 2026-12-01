# Daily-short bot: write and stage one video (hands-free)

You are running **unattended on a GitHub Actions runner** for the daily-short bot. Nobody is watching: never
ask a question and never wait for an answer. Decide sensibly and carry on.

This runner is not the Chromebook described in CLAUDE.md:
- Use `python` (packages are already installed), not `.venv/bin/python`.
- Blender is not installed. Never run `make_video.py preview`, `final` or `demo`, `setup_check.py`, or
  `cloud_render.sh`. Drawing happens in the next job. Don't run git: the workflow commits for you.

## The idea (already chosen by the user on Telegram)

```json
{idea}
```

Folder name: **`{name}`** (use exactly this).

## Do this

Follow `.claude/commands/new-short.md` **steps 2, 3 and 4** exactly (the script, staging `plan.json`, then voice
and check), with all their rules. Read the files they point to before you start: the `town-story-scripts` skill,
the `make-town-video` skill step 3, `bounce/STORY_PIPELINE.md` (whole file), the `bounce/tools/plan_story.py`
docstring and `examples/demo/plan.json`. Also look at `videos/lie_hair/` for a finished example.

- Length: **60 s, about 270 words** (count them; the voice speaks ~270 words a minute and is never sped up or slowed down). Keep the idea's first line, loophole and ending unless a part
  can't be animated; then change that part and keep the full circle.
- Commands:
  ```
  python make_video.py new {name} --text "<the whole script>"
  python make_video.py cast
  python make_video.py voice {name} --target 60
  python make_video.py check {name}
  ```
- Fix **every** `check` problem in plan.json and run `check` again until it prints `0 problem(s)`. Re-run
  `voice {name} --target 60 --redo` only if you changed the script text (each voice costs ElevenLabs credits).
  Never change the voice settings: if ElevenLabs fails, the tool falls back to Brian by itself. If after many honest tries one problem
  can't be fixed, rewrite that line of the script so it can be shown, re-voice, and check again.

- **The cover** (a top-level `"cover"` in plan.json; the cloud draws it as the first ~1.5 s and as the YouTube
  thumbnail): `"text"` = the rule in 3-7 punchy words, ALL CAPS, ending in one emoji (😳 😱 💀 🤯 😭 😬), like
  `"LIES GROW HAIR 😳"`; `"chars"` = the 1-3 main characters, each `{{"who": role, "face": ..., "pose": ...}}` with a
  face from `assets/generated/faces` and a pose from `POSES` in `bounce/moves/act.py` that sells the premise (shock +
  hands_on_head, smug + arms_crossed, terror + cover ...). `check` reports a missing or bad cover.

Lessons from earlier bot videos (the first one, fall_clock, had all three problems):
- **The hook is a close shot.** Beat 1 shows the main character big in frame, mid-action, with the rule's sign or
  effect readable in the first second. No wide shot of tiny people for the opening.
- **Nothing between the camera and the actors.** Don't add big props in front of the stage (sets already have
  their own equipment). If a prop must be in the beat, put it beside or behind the actors.
- **The last shot is one you can trust.** Use verbs already used in `videos/*/plan.json` for the ending, and keep
  two actors from overlapping (no `scoop`/carry-style contact on the final shot).

## Finally: `bounce/clips/{name}/meta.json`

```json
{{
  "title": "2-4 word title",
  "youtube_title": "The rule itself, as the script's first sentence says it, under 90 characters, e.g. \"In this town, laughing at a fall costs one second\"",
  "youtube_description": "The first line of the script, a blank line, then 3-5 hashtags (#roblox #robloxstory #shorts ...)",
  "youtube_tags": ["roblox", "roblox story", "..."],
  "tiktok_caption": "One hooky sentence + 4-6 hashtags, under 300 characters"
}}
```

No copyrighted names, characters or music. When everything is done and `check` says `0 problem(s)`, end your
answer with the line `DONE {name}`. If you truly could not finish, end with `FAILED: <one-line reason>`.
