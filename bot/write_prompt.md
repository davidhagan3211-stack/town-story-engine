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

## This run: phase **{phase}**

The video is made in two steps so a harsh, independent critic sees it before any credits are spent:
1. **draft** (now, if the phase is draft): the script + a fully staged `plan.json` + the cover. **No voice.** End
   with `DRAFT {name}`. A separate critic session (`bot/critic.md`) then scores it out of 100 with concrete fixes.
2. **final**: the critic's review comes back to you as the next message in this same session (or, if this session
   could not be resumed, it is appended below). Apply **every** fix, then voice, check, meta. End with `DONE {name}`.

In the final phase the folder already holds the draft; change it in place (`make_video.py new` keeps plan.json:
write the new script.txt yourself if you rewrite lines, and keep plan.json's beat texts identical to it).
Work efficiently (the bot runs on a shared Claude usage limit; every turn re-sends everything so far):
- Everything you need to read is in the **reference pack** at the end of this message. Don't open those files, list
  the repo, or grep/read engine source (`bounce/`, `make_video.py`) to discover features.
- **Never change engine code** (anything under `bounce/` except your own `bounce/clips/{name}/`, `make_video.py`,
  `assets/`): the render job draws from a fresh checkout, so an engine edit never reaches the video. If the premise
  needs something the engine can't draw, stage it with documented features (props, scale tools, camera, reactions).
- Write `script.txt` and the whole `plan.json` in ONE step (one file write or one small generator script), then run
  `python bounce/tools/variety_check.py bounce/clips/{name}/plan.json` (and `check` in the final phase) and fix every
  problem it lists in one batch. Aim for well under 10 turns.

## Do this

Follow `.claude/commands/new-short.md` **steps 2, 3 and 4** (the script, staging `plan.json`, then voice and check),
with all their rules **except where the creative standard below overrides them** (the "full circle" ending is now
one option, not a must). The files they point to are in the reference pack below, verbatim: the
`town-story-scripts` skill, the `make-town-video` skill step 3, `bounce/STORY_PIPELINE.md` (whole file), the
`bounce/tools/plan_story.py` docstring, `examples/demo/plan.json`, part of `videos/lie_hair/` as a finished example,
the cast, sets, faces, sound effects, the picture words `check` enforces, and `bot/lessons.md` (what the real
YouTube retention of earlier videos taught us). Lessons refine the creative standard below; where one contradicts it (e.g. "don't spend effort on the camera"), the standard wins.

## Creative standard 2 (user, 2026-12-08): retention first

Our primary objective is fewer swipe-aways and higher retention. Be extremely critical: a video that renders is
not automatically good. Keep the narrator, the Roblox look and the engine; put the effort into the story, the
staging and the camera. Put `"standard": 2` at the top level of plan.json (check then enforces the camera rules).

Retention structure (flexible, not a formula every story must follow; scale it to the length):
| time | job |
|---|---|
| 0-2 s | **Scroll-stopping event**: the unusual rule ALREADY happening at its most extreme, big in frame. Never an ordinary scene first. |
| 2-8 s | **Establish the problem**: why it matters to the hero. |
| 8-20 s | **Escalation**: increasingly entertaining consequences, each bigger than the last. |
| 20-35 s | **Unexpected complication**: something the viewer didn't predict. |
| 35-50 s | **Climax**: the hero's biggest problem, solved or lost with physical action. |
| 50-60 s | **Reward**: a satisfying ending or a surprising twist. |

- **Stronger concepts, unpredictable endings.** Not every episode needs a loophole. Use betrayals, rivalries,
  backfiring fixes, embarrassing situations and emotional decisions. Break the old pattern
  (rule -> break rule -> punishment -> loophole -> solution) whenever something better fits.
- **Exaggerate the consequences.** If the premise is hair growth, the hair should end up filling rooms, knocking
  over furniture and trapping people, not a few strands. Use the engine's scale tools: `mane` to 1, followers
  crowds, creature `scale_keys`, props with `path` (things flying, falling, crashing), `sink`, `drop`, flying,
  falls on several people at once. Damage stays in later beats.
- **The camera tells the story.** Hand-write `"shots"` for every beat, chosen by purpose: close/xclose = emotion and
  reactions (a reaction shot after every big event), height `ground` = danger, power and impacts (with `kick`),
  `high`/`top` = overhead scale, `wide` = how big the consequence has become, `follow` on runs. Never the same
  composition twice in a row. Check fails a plan where over 40 % of shots are medium at chest height, under 20 %
  are close-ups, or there are fewer than 3 low, 2 high/overhead and 2 wide shots.
- **Expressive characters.** Every beat: a face change (`face`) and a body action on its key word (`shock`,
  `pose` with arms, `point`, `jump`, `fall`, `run`, `hop`, `look`), never people standing in a line while the
  narrator explains.
- **Living secondary characters and sets.** Others react, laugh (`face` laugh + `pose`), point, run away, get
  dragged in, betray or help: give each named character a moment. Use the sets creatively (different corners,
  furniture used, props in hands, extras reacting with `life`), not the same wide of the same hallway.
- **Pacing, comedy, suspense.** A new picture every 1-2 s, at least two real laughs, one moment of genuine
  suspense, no line that only explains. Short punchy sentences.
- **No title card: frame 0 is your hook.** The video starts directly on beat 0 (the cover is only the YouTube
  thumbnail), so the first frame must already be extraordinary, with a sound effect at 0 and the first words at once.
- **Completion and rewatches.** The payoff lands in the last second (no wind-down after the punchline). Make the
  ending loop: the last line/picture leads back into the first (the ending sets up the opening, or plants a detail
  only noticed on a second watch), so the video replays seamlessly.

## Steps and commands

- Length: **60 s, about 270 words** (count them; the voice speaks ~270 words a minute and is never sped up or
  slowed down). Keep the idea's premise (its first line); the middle and the ending may change when that makes a
  stronger video (the critic will push for it).
- **Draft phase:**
  ```
  python make_video.py new {name} --text "<the whole script>"
  python make_video.py cast
  python bounce/tools/variety_check.py bounce/clips/{name}/plan.json     # camera rules: must print 0
  ```
  Stage every beat fully (sets, places, actions, faces, hand-written shots, cover). No `voice`: it costs credits.
- **Final phase:** apply the review's fixes, then
  ```
  python make_video.py voice {name} --target 60
  python make_video.py check {name}
  ```
- Fix **every** `check` problem in plan.json and run `check` again until it prints `0 problem(s)`. Re-run
  `voice {name} --target 60 --redo` only if you changed the script text after voicing (each voice costs
  ElevenLabs credits). Never change the voice settings: if ElevenLabs fails, the tool falls back to Brian by itself.
  If after many honest tries one problem can't be fixed, rewrite that line of the script so it can be shown,
  re-voice, and check again.

- **The cover** (a top-level `"cover"` in plan.json; the cloud draws it as the YouTube thumbnail only: the video itself
  starts on your hook at frame 0, so beat 1 must grab the viewer by itself, with narration and a sound effect at once): `"text"` = the rule in 3-7 punchy words, ALL CAPS, ending in one emoji (😳 😱 💀 🤯 😭 😬), like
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

No copyrighted names, characters or music. **Draft phase:** stop after script.txt + plan.json (+ cover in plan.json),
run nothing that costs credits, and end with the line `DRAFT {name}`. **Final phase:** when everything is done and
`check` says `0 problem(s)`, end your answer with the line `DONE {name}`. If you truly could not finish, end with `FAILED: <one-line reason>`.
