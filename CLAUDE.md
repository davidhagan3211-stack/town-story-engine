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
| voice (default for every video) | **Permanent narrator: ElevenLabs voice `bCTo4vDa5KCnTm120jcQ`** (owner 2026-12-16, for every Roblox story, bot and uploads; verified by `voice-check.yml`). Set in `settings.py` `elevenlabs_voice` (+ `make_voice.py` DEFAULT_VOICE); the `ELEVENLABS_VOICE_ID` secret is no longer used. `ELEVENLABS_API_KEY` in keys.env / GitHub secrets. **Sent with no voice_settings**, model **eleven_v3**, **used exactly as returned** (natural delivery: no speed or pitch change unless the owner asks). Measured pace **~126 words/min**, so **~125 words per 60 s**. **Fallback, automatic** if ElevenLabs fails or runs out of credits: edge-tts `en-US-BrianNeural`, speed 0.81, pitch +22Hz; the bot's Telegram message warns. Plan: **Creator** (~100k credits/month). Earlier: the user's own voice via the secret (2026-12-01 to 12-15), Brian, Andrew. Don't switch voices or add processing without being asked. |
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

**Telegram control panel** (owner, 2026-12-16, parity with the Stick Happens studio bot, but fully independent):
`bot/control.py` answers /menu /status /settings /now /custom /drafts /pause /resume /stop /narrator /analytics
/costs /videos and inline buttons, from `bot/listen.py` (`telegram-commands.yml`, every 10 min) and from `bot/pick.py`
while an idea list waits. Settings persist in `state.json` on this repo's own **`atw-state`** branch (`bot/state.py`;
git history = audit log): auto publish, visibility, upload time (YouTube publishAt), start times / videos per day
(08/12/16/20 UK), idea wait (0 = automatic), quality bar (critic score; below = held), pause, emergency stop, drafts.
Scheduled starts come from **`atw-slots.yml`** (`bot/slots.py`), which starts daily-short.yml (it no longer has its
own crons). Held drafts: preview / approve (`publish-draft.yml`) / reject / redo. **Defaults = the old behaviour**
(08:00 + 16:00, public at once, 60 min pick, no hold). The narrator `bCTo4vDa5KCnTm120jcQ` is shown, never
changeable from Telegram. Tests: `python3 bot/test_control.py` (offline) + `atw-bot-selftest.yml` (live, branch).

**Infrastructure details** (Telegram delivery and `/videos`, how the cloud render works, timings, the cover/thumbnail,
voice-file handling, gotchas, the bot's Claude passes and the retention loop) are in **`.github/CLAUDE.md`**, which
Claude Code loads by itself when a session reads anything under `.github/`. Two rules from it that always apply:
**no cover card** (every video starts on the animated hook at frame 0; `cover.jpg` is only the thumbnail) and
**voice files are never committed** (`videos/*/audio/vo_raw.*` is git-ignored).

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
- The bot's Claude passes and the retention loop: see `.github/CLAUDE.md`.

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
- About 60 s / **~125 words** is the default length (the narrator on Eleven v3 speaks ~126 words/min at its own speed; renders in ~41 min). No copyrighted music.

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

## Rules for every session (all channels, permanent)

- Never print, commit or store in memory files any password, API key, OAuth token or auth code; never send them
  through Telegram. Secrets live in git-ignored `keys.env` and GitHub secrets only.
- No purchases, subscriptions, paid APIs or other spending without the user's explicit approval of the cost.
- Each channel keeps its own login: never copy a YouTube token between channels.
- Branches: work on the branch the session names; merge into `main` only with the user's explicit permission.

## Project memory (read only what the task needs)

| file | holds |
|---|---|
| `memory/channels.md` | every channel: repo, YouTube id, schedule, narrator, bot, Telegram bot |
| `memory/decisions.md` | the user's decisions, newest first, one dated line each |
| `memory/problems.md` | known problems and the fixes that worked (symptom -> cause -> fix -> where) |
| `memory/progress.md` | current state and outstanding tasks: update it before ending a session |
| `memory/README.md` | how the memory works and how to keep it small |

Search instead of reading whole files: `python3 memory/recall.py WORD [WORD ...]` prints only the matching entries
(`--all` = every .md in the repo; `--check` = secret scan, run before committing memory). When the user decides
something, a problem is fixed, or a task changes, add or edit ONE line in the matching file.
