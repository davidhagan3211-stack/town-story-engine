# Progress and outstanding tasks (keep short; update before ending a session)

Updated 2026-12-09 (retention loop).

## In progress
- [ATW] Analytics from the iPhone: CONNECTED 2026-12-08 (run job 147851571397, commit d10efb1, success): channel
  InThisTown UCqZ0ynn1-quPOdI9Ros9SlA, scopes youtube.readonly + yt-analytics.readonly, secret
  ATW_ANALYTICS_REFRESH_TOKEN saved, first real retention report sent (artifact retention-report).
- [ATW] Retention loop now deterministic (bot/retention.py, baseline file, directives + references in lessons.md):
  on the branch, real run 48174147499 OK. Needs main (with the analytics files) to run on schedule.
- [ATW] Draft optimisation tested on the branch (dry run 48165152328); merge to main needs the user's OK.

## Outstanding
- [ATW] Ask the user to merge ONLY analytics-connect.yml, analytics_connect.py, retention.py, retention.yml,
  ANALYTICS_IPHONE.md to main (scheduled retention runs from main; until then it is views-only).
- [ATW] Old Chromebook route (`youtube_auth.py --analytics`) is no longer needed.
