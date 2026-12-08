# Project memory: how it works

Goal (user, 2026-12-08): fresh Claude Code sessions keep the project's knowledge while loading as little as possible.

Layers, cheapest first:
1. Root `CLAUDE.md`: loaded into EVERY session (and every bot `claude -p` pass run in this repo). Only identity,
   permanent rules and this index. Keep it under ~8 KB.
2. Folder `CLAUDE.md` files (e.g. `studio/CLAUDE.md`): Claude Code loads them by itself only when the session reads
   files in that folder. Put area-specific rules there.
3. `memory/*.md`: read on demand. Search first: `python3 memory/recall.py WORD ...` prints only matching entries.
4. Long docs (`PROJECT_STATE.md`, `channel2/CREATIVE_GUIDE.md`, `channel2/studio/README.md`, town's
   `bounce/STORY_PIPELINE.md`): the full detail, read only the section you need.

Writing rules:
- One entry = one line (a bullet or a table row), dated `YYYY-MM-DD`, tagged with the channel in brackets:
  `[NS]` Never Solved, `[MM]` Minute Mayhem (Channel 2), `[ATW]` And Then What, `[all]`.
- Change an entry when it stops being true; move finished tasks from progress.md into decisions/problems as one line.
- Never write passwords, API keys, OAuth tokens or auth codes. `python3 memory/recall.py --check` before committing.
- `channels.md` is kept identical in both repos (survive-shorts and town-story-engine).

Why not Obsidian (checked 2026-12-08): an Obsidian vault is just a folder of Markdown, which these files already are,
so the repo can be opened as a vault for free to browse it. Claude gains nothing from it: cloud sessions and the
GitHub Actions bots can't reach a desktop app, an Obsidian MCP server would add its tool definitions to every
session's context, and Obsidian Sync is a paid subscription.
