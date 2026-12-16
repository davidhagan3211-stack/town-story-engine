# Decisions (newest first; one line each; the user's words in quotes where it matters)

- 2026-12-16 [ATW] Telegram CONTROL PANEL (owner: "functional parity with Canusurvivebot", bots fully independent, keep auto public publishing + schedule, no spending): bot/control.py + state on the atw-state branch + atw-slots.yml schedule + publish-draft.yml; defaults reproduce the old behaviour. See CLAUDE.md "Telegram control panel".

- 2026-12-16 [ATW] NEW PERMANENT NARRATOR (owner): ElevenLabs bCTo4vDa5KCnTm120jcQ for every Roblox story (bot + uploads), VERIFIED by voice-check.yml (real take, sample sent on Telegram); saved in settings.py elevenlabs_voice + make_voice DEFAULT_VOICE (ELEVENLABS_VOICE_ID secret and TX3L... fallback no longer used). Natural delivery: eleven_v3, no voice_settings, no speed/pitch change; measured ~126 wpm, so 60 s = ~125 words (was ~270). Tutorial visual changes (bot/REFERENCE_TUTORIAL_2026-12-16.md) wait for the owner's approval of a private comparison.
- 2026-12-08 [ATW] v3 merged to main after tests (render lie_hair: hook at frame 0; dry run: -18% tokens, same critic score).
- 2026-12-08 [all] Project memory system: slim root CLAUDE.md + folder CLAUDE.md + `memory/` + `recall.py`; Obsidian not adopted (see README.md).
- 2026-12-08 [ATW] No 1.5 s cover card: frame 0 is the animated hook with narration and sound; cover.jpg kept as thumbnail only.
- 2026-12-08 [ATW] Analytics: separate read-only login `YT_ANALYTICS_REFRESH_TOKEN` (`bot/youtube_auth.py --analytics`); upload login untouched.
- 2026-12-08 [ATW] Claude passes optimised: one writer session resumed after an inline critic; usage logged per pass (usage.jsonl).
- 2026-12-08 [ATW] Creative standard 2, "retention first": 0-2 s scroll-stopper, varied camera (variety_check), 2-4 word captions, stronger endings.
- 2026-12-08 [ATW] Telegram delivery after every public upload: iPhone MP4 < 30 MB + link + title + runtime + cost; `/videos`.
- 2026-12-01 [ATW] Voice files never committed; YouTube uploads public.
