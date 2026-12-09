# Known problems and fixes (symptom -> cause -> fix -> where)

- [ATW] "Hook hold at 3 s" 124 % / misread as swipe-aways -> audienceWatchRatio counts loops (starts 1.25-1.6 on Shorts); engagedViews/views is lowered by loops too; Studio's swiped-away vs stayed has no API metric -> watch_3s + engaged_share reported as reference only, ranking = % viewed + completion + rewatch estimate -> bot/retention.py.
- [all] Bot production fails with usage_limit_reached -> the shared Claude 5-hour limit (user sessions, tests, three
  channels) -> run heavy tests away from 08:00/09:00/14:00/16:00; MM pauses and resumes (`claude_run.py`); ATW fails the slot.
- [all] Workflow file unparseable ("No jobs were run") -> unquoted `: ` in a one-line `run:` -> use `run: |`; run actionlint.
- [all] workflow_dispatch on a branch fails -> the workflow file must also exist on main.
- [ATW] ubuntu-24.04 runners have no FFmpeg; apt mirrors can hang 15-50 min -> apt .deb cache (actions/cache) +
  Acquire retries/timeouts in `.github/actions/setup`; Telegram delivery installs FFmpeg lazily AFTER the upload
  (`bot/videos.py need_ffmpeg`), so a slow mirror never blocks publishing.
- [ATW] Static FFmpeg download from GitHub releases was refused by the session's safety check -> use Ubuntu's apt package.
- [ATW] Retention report ranks by views only -> the upload login lacks the yt-analytics scope -> analytics login (decisions).
- [ATW] Retention "weak spots" were noise from the natural tail -> rank by excess loss over the median, one per beat.
- [ATW] download.blender.org answers 403 to CI -> Blender 5.2.5 pinned + cached in the setup action, mirrors as fallback.
- [ATW] A resumed Claude session's total_cost_usd is cumulative -> the final pass looked 2.6x dearer than it was ->
  `bot/claude_pass.py` saves the cost next to the session file and subtracts it (2026-12-08).
- [ATW] Draft pass burned turns reading guides twice, scanning engine source and editing engine code (lost at render)
  -> reference pack + 'never change engine code' rule (bot/prompts.py, write_prompt.md); trace with claude_pass --trace.
- Analytics run says "callback page isn't online (HTTP 200)" -> checked for 'minute-mayhem-oauth-v1', which is only in oauth.js -> check 'minute-mayhem-oauth' -> bot/analytics_connect.py preflight
