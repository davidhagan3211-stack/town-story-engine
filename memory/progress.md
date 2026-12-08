# Progress and outstanding tasks (keep short; update before ending a session)

Updated 2026-12-08 (handover before /clear).

## In progress
- [ATW] Analytics from the iPhone (branch `claude/keen-knuth-amfuv4`, commit d284a33): `analytics-connect.yml` +
  `bot/analytics_connect.py`, guide `ANALYTICS_IPHONE.md`. User added secrets ATW_ANALYTICS_CLIENT_ID/_SECRET
  (MM's "Minute Mayhem studio" Web client) and enabled the Analytics API. Start a run = change
  `bot/connect/request.txt` and push (the workflow isn't on main, so no Run button yet). Run 2 (job 147849268615, 21:58 UTC) stopped at preflight: the secret ATW_ANALYTICS_CLIENT_ID does not end in
  .apps.googleusercontent.com (wrong value pasted; also why Google said invalid_client in run 1). NEXT: user
  re-enters ATW_ANALYTICS_CLIENT_ID (Google Cloud > Clients > Minute Mayhem studio > Client ID, the long
  "....apps.googleusercontent.com" text, not the secret), then push request.txt to start the Telegram sign-in. If it fails again, read
  the job log (`gh api repos/.../actions/jobs/<id>/logs`; check-run id via commits/<sha>/check-runs).
- [ATW] Draft optimisation tested on the branch (dry run 48165152328); merge to main needs the user's OK.

## Outstanding
- [ATW] After the sign-in succeeds: Telegram confirms channel + id, secret ATW_ANALYTICS_REFRESH_TOKEN saved, the
  run sends a real retention report. Then ask the user to merge ONLY analytics-connect.yml, analytics_connect.py,
  retention.py, retention.yml, ANALYTICS_IPHONE.md to main (scheduled retention runs from main; until then it is
  views-only, unaffected).
- [ATW] Old Chromebook route (`youtube_auth.py --analytics`) is no longer needed.
