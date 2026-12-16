# Decisions (newest first; one line each; the user's words in quotes where it matters)

- 2026-12-16 [ATW] NEW PERMANENT NARRATOR (owner): ElevenLabs voice bCTo4vDa5KCnTm120jcQ for every Roblox story (bot + uploads); natural delivery first (eleven_v3, no voice_settings, no speed/pitch change). Save in settings.py elevenlabs_voice + DEFAULT_VOICE ONLY after voice-check.yml verifies it (old: ELEVENLABS_VOICE_ID secret, fallback TX3LPaxmHKxFdv7VOQHJ). Visual changes from the 2026-12-16 tutorial (bot/REFERENCE_TUTORIAL_2026-12-16.md) wait for the owner's approval of a private comparison.
- 2026-12-08 [ATW] v3 merged to main after tests (render lie_hair: hook at frame 0; dry run: -18% tokens, same critic score).
- 2026-12-08 [all] Project memory system: slim root CLAUDE.md + folder CLAUDE.md + `memory/` + `recall.py`; Obsidian not adopted (see README.md).
- 2026-12-08 [ATW] No 1.5 s cover card: frame 0 is the animated hook with narration and sound; cover.jpg kept as thumbnail only.
- 2026-12-08 [ATW] Analytics: separate read-only login `YT_ANALYTICS_REFRESH_TOKEN` (`bot/youtube_auth.py --analytics`); upload login untouched.
- 2026-12-08 [ATW] Claude passes optimised: one writer session resumed after an inline critic; usage logged per pass (usage.jsonl).
- 2026-12-08 [ATW] Creative standard 2, "retention first": 0-2 s scroll-stopper, varied camera (variety_check), 2-4 word captions, stronger endings.
- 2026-12-08 [ATW] Telegram delivery after every public upload: iPhone MP4 < 30 MB + link + title + runtime + cost; `/videos`.
- 2026-12-01 [ATW] Voice files never committed; YouTube uploads public.
