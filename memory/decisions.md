# Decisions (newest first; one line each; the user's words in quotes where it matters)

- 2026-12-09 [ATW] Directives from the Height Thief review (predicted 7.4/10, not measured): premise once / one rule, no empty sky or ground, stakes + urgency, stronger comic twist, ending loops to the opening. On main (70072f9), in lessons.md + retention.py DIRECTIVES; tested against real analytics.
- 2026-12-09 [ATW] Retention (user): references Complaint Elves, Gold Teeth, Don't Whisper; directives: no needless character intros, immediate physical consequences, no narrated stillness, escalating events; compare new videos to the frozen baseline 68 % viewed / 46 % completion (bot/retention_baseline.json); permanent rules only with repeated evidence (>=3 judged videos, 2 reports, >=12 judged, user agrees); analytics deterministic, no Claude pass; keep 2 public uploads a day.
- 2026-12-08 [ATW] Draft pass: guides + inventories inlined by bot/prompts.py pack(), no engine edits, tools dropped: draft 22 turns/1.42M -> 5 turns/0.33M; whole writing 1.18M -> 0.76M, critic 58 (same range). On the branch; main awaits the user's OK.
- 2026-12-08 [ATW] v3 merged to main after tests (render lie_hair: hook at frame 0; dry run: -18% tokens, same critic score).
- 2026-12-08 [all] Project memory system: slim root CLAUDE.md + folder CLAUDE.md + `memory/` + `recall.py`; Obsidian not adopted (see README.md).
- 2026-12-08 [ATW] No 1.5 s cover card: frame 0 is the animated hook with narration and sound; cover.jpg kept as thumbnail only.
- 2026-12-08 [ATW] Analytics: separate read-only login `YT_ANALYTICS_REFRESH_TOKEN` (`bot/youtube_auth.py --analytics`); upload login untouched.
- 2026-12-08 [ATW] Claude passes optimised: one writer session resumed after an inline critic; usage logged per pass (usage.jsonl).
- 2026-12-08 [ATW] Creative standard 2, "retention first": 0-2 s scroll-stopper, varied camera (variety_check), 2-4 word captions, stronger endings.
- 2026-12-08 [ATW] Telegram delivery after every public upload: iPhone MP4 < 30 MB + link + title + runtime + cost; `/videos`.
- 2026-12-01 [ATW] Voice files never committed; YouTube uploads public.
2026-12-08 [ATW] YouTube Analytics is connected from the iPhone (analytics-connect.yml + bot/analytics_connect.py, reusing MM's Web client + survive-shorts docs/oauth/ + ntfy.sh): read-only login saved as ATW_ANALYTICS_REFRESH_TOKEN after the channel id matches the upload login; guide ANALYTICS_IPHONE.md.
