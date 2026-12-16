# Channels (identical copy in survive-shorts and town-story-engine)

| channel | YouTube id | repo | what | schedule (UK) | narrator | Telegram bot |
|---|---|---|---|---|---|---|
| [ATW] And Then What | (in the upload login) | davidhagan3211-stack/town-story-engine | "In this town..." Roblox stories, Blender EEVEE on 20 runners | ideas 08:00 + 16:00, public upload when rendered | ElevenLabs bCTo4vDa5KCnTm120jcQ (permanent, owner 2026-12-16), eleven_v3, natural pace ~126 wpm | @Roblox3211bot "🎬 AND THEN WHAT" |
| [NS] Never Solved | UCHFDT1uFqnRunOdmbb1Mm6Q | davidhagan3211-stack/survive-shorts | "Would you survive...?" stickman Shorts (`free/`) + the 3D studio (`studio/`) | 09:00 + 16:00 only if repo var SCHEDULE_ON=true | stickman: ELEVENLABS_VOICE_ID secret; studio: rU18Fk3uSDhmg5Xh41o4 | own bot "🧭 NEVER SOLVED" |
| [MM] Minute Mayhem (Channel 2) | UCIvYzCDl30jmX1rMyHDcEpw | survive-shorts `channel2/` | narrated what-if stories, cut-out hero, 9:16 1080x1920 30 fps | ideas 09:00 + 14:00, public 12:00 + 19:00 | Joey mUfWEBhcigm8YlCDbmGP at 0.90x | studio bot (`c2-studio-bot.yml`) |

- [all] Claude for every bot = the user's subscription (`CLAUDE_CODE_OAUTH_TOKEN`); its 5-hour limit is shared by all
  three channels and the user's own sessions. Heavy tests at bot times can make a production fail.
- [all] Free GitHub Actions minutes (public repos, standard runners) only; ElevenLabs credits are the only spend.
