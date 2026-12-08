# .github/: the cloud render, the bot and delivery (infrastructure rules)

Claude Code loads this file automatically when a session reads files under `.github/` (moved here verbatim from
the root CLAUDE.md on 2026-12-08 so every other session, and every bot pass, loads less).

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

## The bot's Claude passes and the retention loop (creative standard 2)

- The bot's write job (optimised 2026-12-08, user: "I am already experiencing Claude usage limits"): **one writer
  session** (`bot/write_prompt.md`, draft: script + plan, no voice) -> **critic** (`bot/critic.md`, a separate
  session with the script, a plan summary `bot/plan_summary.py` and the lessons INLINE, <= 6 turns, scoring 10
  retention items incl. rewatch/loop out of 100 with concrete fixes) -> the writer session is **resumed** with the
  review (`bot/final_prompt.md`: applies every fix, voice, check; a fresh full session only if resuming fails) ->
  a one-turn, no-tools final score. Prompts: `bot/prompts.py`; every pass runs through `bot/claude_pass.py`, which
  logs real usage to `usage.jsonl` (committed in `videos/<name>/`, summed in meta.json "claude", shown on
  Telegram). No credits are spent before the critic has run. Test free: `creative-dryrun.yml` (mode old|new|both).
- Real retention (`retention.yml`, Mondays + Thursdays + by hand; `bot/retention.py`, **deterministic, no Claude
  pass**; user 2026-12-08): per video avg % viewed (exact), completion and watch ratio at 3 s (from
  audienceWatchRatio, which counts replays, so it starts above 1 on Shorts: the 3 s value is NOT the swipe-away
  rate), engaged share = engagedViews/views (the API's nearest proxy for Studio's stayed-to-watch; null when the API
  refuses it), rewatch = an ESTIMATE (opening plays above 1 per view), and the sharpest losses mapped to the beat on
  screen -> `bot/lessons.md` (user's directives + reference videos + new videos vs the frozen baseline
  `bot/retention_baseline.json` 68 % viewed / 46 % completion + rule-evidence gate + weak spots + table) +
  `bot/retention.json` + Telegram. Read by the picker, writer and critic. Permanent creative rules only with
  repeated evidence (>= 3 judged videos, two reports, >= 12 judged on the channel, the user agrees). `--claude` =
  optional hypotheses, manual only. Login: `ATW_ANALYTICS_*` (iPhone sign-in, `analytics_connect.py`); without
  it, views only.
