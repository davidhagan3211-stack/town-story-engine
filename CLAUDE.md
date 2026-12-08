# Town Story Engine: read this first

This folder makes vertical "In this town..." Roblox-style story Shorts (about 30-150 s): blocky characters in real
Roblox clothing, bouncy animation, a cut every second or two, 2-4 word phrase captions (the spoken word in yellow) and a narrator. Blender draws the
pictures; Python does everything else. **In this copy, Blender runs in the cloud (GitHub Actions), never on this
computer: read "This setup" below first. It overrides anything else in this file or the skills.**

## This setup: cloud rendering on GitHub Actions

| what | value |
|---|---|
| this computer | a Chromebook (Linux), **2.7 GB RAM**. **Never install Blender here** and never run `make_video.py preview`, `final` or `demo` (they start Blender). `setup_check.py --fix` and the `setup` skill would install Blender: don't run them, even though `settings.json` doesn't exist (the defaults are fine; voice = free Microsoft voice). |
| GitHub repo | **davidhagan3211-stack/town-story-engine** (public fork of CocajolaOffical/town-story-engine; remote `origin`, the original is `upstream`). `gh` is at `~/.local/bin/gh`. |
| local Python | `.venv/` (requirements.txt, not committed). Use `.venv/bin/python make_video.py ...` for `new`, `cast`, `voice`, `check`: they are light and run fine here (voice ~90 s, check ~15 s for 60 s of video). |
| voice (default for every video) | **The user's own ElevenLabs voice** (`ELEVENLABS_VOICE_ID` + `ELEVENLABS_API_KEY` in keys.env and GitHub secrets; the key may only make speech: it can't read the voice's name, settings, plan or history). **Sent with no voice_settings** (= the settings saved on the voice in the account), model `elevenlabs_model` in settings.py = **eleven_v3** (the user's pick 2026-12-01: sample B matched the website), and **used exactly as returned**: no speed, pitch, pause cutting or 24 kHz step (`vo_prep.py` passes it through when `audio/voice_used.txt` starts with `elevenlabs`). Its own pace with v3 is ~275 words/min, so **~270 words (~1,450 characters) per 60 s**. Samples: `voice-samples-4/A_raw_multilingual_v2.mp3`, `B_raw_v3.mp3`. **Fallback, automatic** if ElevenLabs fails or runs out of credits: edge-tts `en-US-BrianNeural`, speed 0.81, pitch +22Hz (~160 words/min, so a 270-word script runs ~80 s after the 1.25x max speed-up); the bot's Telegram message warns. Each `voice --redo` costs credits again. Plan: **Creator** (~100k credits/month; ElevenLabs bills ~0.44 credits per character on this account, ~640 per video). Earlier: Brian (2026-12-01), Andrew speed 1.1 before that; Guy rejected. Don't switch voices or add processing without being asked. |
| make a video | **`/new-short [idea]`** (`.claude/commands/new-short.md`): idea (or 3 pitches) -> script -> plan.json -> voice -> check -> cloud render -> `finished/<name>.mp4`. |
| render only | `./cloud_render.sh <name> [final\|preview]`: copies the video to `videos/<name>/` (script.txt, plan.json, story.py, audio/music.*, audio/voice_used.txt; **never the voice file**), commits + pushes, starts the `render` workflow with the local voice length as `target_seconds`, waits, downloads to `finished/<name>.mp4`. |
| test a new effect | `gh workflow run scene-test.yml -f scene=bounce/scenes/<test>.py [-f env="SET=cafeteria"]`: one runner draws a test scene (~5 min), artifact `scene-<test>` = every frame + contact sheets. Use it before a full render whenever engine drawing code changes. |
| finished videos | `finished/` (not committed). The cloud keeps only the `video-<name>` artifact (out.mp4, 30 days). |

**The twice-daily bot** (`.github/workflows/daily-short.yml`, code in `bot/`, built 2026-11-30): at 08:00 and
16:00 UK time `bot/pick.py` mixes seeds (`bot/seeds/`), Claude Code scores 5 ideas, sends them to the user's
Telegram (@Roblox3211bot) and waits 60 min for "1"-"5", "new" or "skip" (no reply = top score). Then Claude Code
(`claude -p`, `CLAUDE_CODE_OAUTH_TOKEN`) follows `bot/write_prompt.md` (script, plan.json, voice, check), the job
re-checks and commits `videos/<name>/` + `meta.json`, `render.yml` is called (it has `workflow_call`), and
`bot/publish.py` uploads to YouTube **public** on And Then What (`YT_PRIVACY` in publish.py; the user's choice 2026-12-01) + TikTok drafts, appends `used_ideas.txt` and sends the links.
Logins reused: YouTube from the user's `youtube-bot` repo (its schedule is switched off), TikTok from `~/clipbot`
(this bot now owns that login: don't run the clip/explainer bots on it; renewed TikTok logins are saved back to
the secret with `GH_SECRETS_TOKEN`). Secrets are set from git-ignored `keys.env`, never printed. Test:
`gh workflow run daily-short.yml [-f idea="..."] [-f quality=preview] [-f upload=false]`.

**Telegram video delivery (user, 2026-12-08; delivery only, production unchanged):** after every successful public
upload `bot/publish.py` calls `bot/videos.py deliver`: an iPhone-safe copy (H.264 High 4.1, yuv420p, 30 fps, AAC,
+faststart, two-pass to < 30 MB; 720x1280 only if a long video would need < 2.3 Mb/s) is sent as a playable video
with the YouTube link, title, runtime and cost ($0 cash + ElevenLabs credits estimated at 0.44/character, 0 when the
Microsoft voice stood in). YouTube always gets the original file. The copy is kept as the 90-day artifact
`tg-<name>`; `videos/<name>/published.json` records the link, runtime, cost and Telegram file_id (instant re-sends).
**/videos** lists the last 15, `/videos N` sends one (file_id, else `tg-`, else the 30-day `video-` artifact
re-encoded). It is answered by `telegram-commands.yml` (every 10 min, `bot/listen.py`, steps aside whenever a
daily-short run is starting or running so it never takes a pick reply) and by `pick.py` while it waits. Test:
`gh workflow run telegram-commands.yml -f send=1`.

**How the cloud render works** (`.github/workflows/render.yml`, helpers in `.github/ci/`, shared setup in
`.github/actions/setup/`):
1. `prepare` (~1.5 min): the voice (the bot's, handed over as the artifact `voice-<name>`; a manual render's
   encrypted take; otherwise made here from the ElevenLabs secrets as a last resort) + timings, `check` (must be `0 problem(s)`; the input
   `strict_check=false` is only for benchmarks), then `plan_chunks.py` cuts every segment into ~12-frame pieces,
   shuffles them and deals them out evenly to the runners.
2. `render` (**20 runners** in parallel, ubuntu-24.04, 4 CPUs, no GPU: Blender 5.2.5 EEVEE on Mesa software
   OpenGL under xvfb): each runner's 2 Blender processes pull pieces from a queue (`render_chunks.py`), draw them
   at **720x1280, 8 samples**, then `finish_frames.py` upscales to **1080x1920** (Lanczos), colour grades (vivid)
   and burns in the captions. Preview = 540x960, no upscale.
3. `assemble` (~4 min): checks every frame arrived, `story_render.py --only-post --grade none --no-captions`
   joins, mixes the sound and encodes, uploads `video-<name>` (out.mp4 only), then **deletes this run's frame
   artifacts** (`frames-<name>-*`) and the working folder artifact (`clip-<name>`).

**Timings** (benchmark 2026-11-30, a 60 s video = 1440 frames, final): **40.6 min** total: prepare 1.5, slowest
runner 35 (render + finish), assemble 4. Mean 19 s/frame per runner (72 frames each). Runner speed varies ~2x with
the CPU GitHub hands out (Xeon 6975P ~12-17 s/frame, EPYC 7763 / Xeon 8370C ~21-28 s/frame) and the slowest runner
sets the time. Render time grows about in line with video length (90 s ~60 min). 20 runners is the most a free
account runs at once; 15 runners took 47 min. 12 samples was ~35% slower. Settled: don't re-tune without being asked.

**No cover card in the video (user, 2026-12-08; replaces the 2026-12-01 rule below):** every video starts on the
animated hook at frame 0 with narration and sound. `cover.py make` now only writes `cover.jpg` (YouTube custom
thumbnail via thumbnails.set, Telegram preview); `--prepend` restores the old card. TikTok's API has no cover
option: the user picks a cover frame when posting the draft.

(history) **The cover (every video, 2026-12-01):** the assemble job runs `bounce/tools/cover.py make` after `out.mp4`: Blender
(Cycles, CPU) renders the plan's `"cover"` characters waist-up, PIL draws the 1080x1920 cover (hook shot blurred +
burst, characters big and centred, the rule in huge yellow/white text with a black outline, top part only), and it
is joined in front as ~1.5 s (36 frames, whoosh + pop; the story's frames are stream-copied, never re-encoded). Also
`cover.jpg` in the `video-<name>` artifact -> `finished/<name>_cover.jpg`, and `bot/publish.py` sets it as the
YouTube custom thumbnail (thumbnails.set; needs a phone-verified channel). TikTok's inbox API has no cover option,
but its default cover is the first frame = the cover. If the cover step fails the video still ships without it.
Add a cover to an already rendered video: `gh workflow run cover.yml -f clip=<name>` (~5 min).

**Voice files are never committed (user's rule, 2026-12-01):** `videos/*/audio/vo_raw.*` is git-ignored; the bot's
write job uploads it as the 1-day artifact `voice-<name>`, render's assemble deletes it. Manual renders
(`cloud_render.sh`) commit the local take **encrypted** as `videos/<name>/audio/voice-mp3.enc` (AES-256, openssl,
key `VOICE_KEY` in keys.env = the `VOICE_KEY` GitHub secret; never print it) and render.yml unlocks it, so the cloud
uses the exact take the local check passed with. The ElevenLabs voice that was
committed (gold_secret) was removed from git history too. Older Brian/Andrew `vo_raw.mp3` files (Microsoft voices) are
still in the repo.

**Gotchas:** Blender 5.2.5 is pinned in the setup action and cached by GitHub, because download.blender.org often
answers 403 to CI (mirrors are the fallback). The engine needs Blender 5.x (`BLENDER_EEVEE`; 4.x fails).
`bounce/clips/*/` is git-ignored, so videos are committed under `videos/<name>/`. Pushing workflow files needs the
gh token's `workflow` scope (`gh auth refresh -h github.com -s workflow`). `smoke.yml` is the one-runner install
test.

## Story rules for this channel

**Creative standard 2 (user, 2026-12-08, permanent): retention first.** "Our primary objective is reducing swipe-away
rates and increasing audience retention. Be extremely critical of every production." Keep the narrator, the Roblox
look, the engine, automatic production and public uploading; improve the creative work:
- Structure (flexible): 0-2 s scroll-stopping event (the rule already happening, at its peak) -> 2-8 s the problem
  -> 8-20 s escalation -> 20-35 s an unexpected complication -> 35-50 s climax -> 50-60 s reward or twist. Not every
  episode needs a loophole; vary the endings. Bigger on-screen consequences (they fill rooms, knock things over,
  trap people), expressive faces and bodies on every line, secondary characters who react, laugh, run, betray.
- Camera: `make_video.py check` enforces `bounce/tools/variety_check.py` on plans with `"standard": 2` (the bot
  requires it via `NEW_STANDARD=1`): at most 40 % medium/chest shots, at least 20 % close-ups, 3 low, 2
  high/overhead and 2 wide shots, never the same composition twice in a row.
- Captions: 2-4 word phrases, the spoken word in yellow (`post.build_captions`; `CAPTIONS=word` = the old style).
- The bot's write job (optimised 2026-12-08, user: "I am already experiencing Claude usage limits"): **one writer
  session** (`bot/write_prompt.md`, draft: script + plan, no voice) -> **critic** (`bot/critic.md`, a separate
  session with the script, a plan summary `bot/plan_summary.py` and the lessons INLINE, <= 6 turns, scoring 10
  retention items incl. rewatch/loop out of 100 with concrete fixes) -> the writer session is **resumed** with the
  review (`bot/final_prompt.md`: applies every fix, voice, check; a fresh full session only if resuming fails) ->
  a one-turn, no-tools final score. Prompts: `bot/prompts.py`; every pass runs through `bot/claude_pass.py`, which
  logs real usage to `usage.jsonl` (committed in `videos/<name>/`, summed in meta.json "claude", shown on
  Telegram). No credits are spent before the critic has run. Test free: `creative-dryrun.yml` (mode old|new|both).
- Real retention (`retention.yml`, Mondays + Thursdays + by hand; `bot/retention.py`): per video hook hold at 3 s
  (swipe-aways), average % viewed, completion, rewatches, vs similar videos, and the sharpest losses mapped to the
  beat, line and shots on screen (`videos/<name>/timings.json`, committed since 2026-12-08) -> `bot/lessons.md`
  (lessons + weak spots + table) + `bot/retention.json` + Telegram. Read by the picker, writer and critic. Needs
  the read-only analytics login `YT_ANALYTICS_REFRESH_TOKEN` (`python3 bot/youtube_auth.py --analytics` on the
  Chromebook; the upload login is never touched); without it, views only.

From the user's notes on Cocajola's tutorial (`~/video-notes/`, see `~/video-notes/INDEX.md`), on top of the
engine's own rules (`bounce/STORY_PIPELINE.md`, `town-story-scripts` skill):
- **Cuts every 3-4 s at most.** The engine's `check` caps shots at 3 s, which meets this; cut often.
- **The story comes full circle** when that is the best ending: "In this town, [strange rule]" -> what it causes ->
  the same rule (or its loophole) resolves it. Since creative standard 2 it is one option among betrayals, rivals,
  backfires and twists, not a must.
- **Bring original ideas.** Claude's stock pitches repeat across everyone using the engine (spelling bee -> bug,
  locked in school, cookie -> float away): check `videos/` and avoid repeats; the user's own ideas come first.
- **The story is what goes viral**, not the polish: spend the effort on the premise, the hook and the ending.
- Watch for **characters phasing in/out** and **off-centre signs**; `check` only checks scenes, not the words: look at
  frames from the finished video before calling it done.
- About 60 s / **~270 words** is the default length (the user's ElevenLabs voice on Eleven v3 speaks ~275 words/min at its own speed; renders in ~41 min). No copyrighted music.

## Who you are talking to

Most people using this folder are beginners: often young, often new to coding and to the terminal. So:

- Talk like a friendly, patient teacher. Short sentences. Plain words. No jargon (say "the program that draws the
  video", not "the renderer"; say "a window where you type commands", not "a shell").
- One step at a time. Say what you are doing and why in one line, then do it.
- Do the work for them. Never tell them to type a command you could run yourself. Only ask them to do what you
  can't: click an installer, sign in to a website, approve a permission, paste their own key into keys.env.
- Never ask them to paste a password, key or cookie into the chat. Keys go in `keys.env` only.
- When something fails, don't dump the error on them. Explain in one sentence, fix it, and carry on.
- Celebrate when the video is done and tell them exactly where the file is.

## Skills (use them)

| when the user... | use skill |
|---|---|
| is new, says "set me up", "get started", "install", "does it work?", or anything fails because something is missing | `setup` |
| wants a video, has an idea or a script, says "make a video" | `make-town-video` |
| wants ideas, a script, a hook or a title | `town-story-scripts` |
| wants a new character, different clothes, their own avatar | `new-character` |

If `settings.json` does not exist yet, the user has not been set up: start with the `setup` skill before anything else.

## The commands (you run these)

```
python setup_check.py [--fix]                        is everything installed? (--fix installs what's missing)
python make_video.py demo                            the built-in test video
python make_video.py cast                            who can be in a video (picture: assets/cast_lineup.jpg)
python make_video.py new <name> --text "script..."   start a video
python make_video.py voice <name> --target <sec>     narration (free voice by default) + word timings
python make_video.py check <name>                    finds staging problems: fix every one
python make_video.py preview <name>                  quick low-res render + contact sheets to look at
python make_video.py final <name>                    full 1080x1920 -> bounce/clips/<name>/out.mp4
python new_character.py ...                          make a character (see CHARACTERS.md)
```

## Rules for every video (the house style)

Full rules: **bounce/STORY_PIPELINE.md**. Read it before staging a video. The main ones:

- **Hook:** the rule is visible and something big moves in the first second.
- **Places:** every line plays in the place it names; backgrounds have extras (`life`); no shot over 3 s.
- **The picture shows what the line says:** every object, place and action a line names is on screen. `check`
  enforces it.
- **No overlaps, no back-of-head shots, nothing blocked or tiny.** `check` reports all of it.
- If the user gives their own script, use it word for word unless they ask for changes.
- You cannot hear the audio. Say so, and ask the user to listen to the voice and music.

## Map

| path | what |
|---|---|
| `make_video.py` | the one command |
| `setup_check.py` | checks and installs everything |
| `settings.json` / `keys.env` | the user's choices (voice etc.) / their private keys (never print these) |
| `audio_tools/make_voice.py` | voices: edge (free, default), kokoro (free, offline), elevenlabs (key) |
| `new_character.py`, `CHARACTERS.md` | making characters |
| `bounce/STORY_PIPELINE.md` | all staging rules, sets, verbs, props, checks |
| `bounce/tools/plan_story.py` | plan.json format (docstring) -> animated segments |
| `bounce/render/`, `bounce/render/setlib/` | sets (built-in and saved) |
| `examples/demo/` | the smallest complete example (script.txt + plan.json) |
| `assets/` | characters, set models, sounds, textures, fonts |
