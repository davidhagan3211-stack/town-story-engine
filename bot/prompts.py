"""Builds the daily-short bot's Claude prompts and reads the critic's answer (creative standard 2, optimised
2026-12-08: the writer keeps one session; the critic gets everything inline).

    python bot/prompts.py draft  IDEA_JSON NAME          -> bot_out/prompt_draft.md
    python bot/prompts.py critic NAME                    -> bot_out/prompt_critic.md (lessons + script + plan summary)
    python bot/prompts.py final  IDEA_JSON NAME REVIEW   -> bot_out/prompt_final.md (the message for the resumed
                                                            writer) + bot_out/prompt_final_full.md (a fresh session's
                                                            fallback: the whole guide + the review)
    python bot/prompts.py review RESULT_TXT OUT_JSON     the critic's answer -> a checked review.json (exit 1 if none)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = Path("bot_out")
SCORES = ["hook", "problem", "escalation", "complication", "climax", "reward", "rewatch", "camera", "acting",
          "comedy_pace"]


def lessons(limit=4000):
    p = HERE / "lessons.md"
    if not p.exists():
        return "(no data yet)"
    t = p.read_text()
    a = t.find("## Lessons")
    return (t[a:] if a >= 0 else t)[:limit]


def _section(text, start, stop):
    a = text.find(start)
    if a < 0:
        return ""
    b = text.find(stop, a + len(start))
    return text[a:b if b > 0 else None].strip()


def pack():
    """The writer's reference pack, built by code (optimised 2026-12-08, measured: the draft spent ~10 of 22 turns
    reading guides, scanning engine source and listing assets, and every later turn carried all of it again).
    The guides are included verbatim; the inventories are generated, so they are always current."""
    import ast
    import subprocess
    R = ROOT
    rd = lambda p: (R / p).read_text() if (R / p).exists() else ""
    parts = []
    add = lambda title, body: body and parts.append(f"### {title}\n\n{body.strip()}\n")
    add("`.claude/commands/new-short.md`", rd(".claude/commands/new-short.md"))
    add("`town-story-scripts` skill", rd(".claude/skills/town-story-scripts/SKILL.md"))
    add("`make-town-video` skill, step 3", _section(rd(".claude/skills/make-town-video/SKILL.md"), "## 3.", "\n## 4."))
    add("`bounce/STORY_PIPELINE.md` (whole file)", rd("bounce/STORY_PIPELINE.md"))
    add("`bounce/tools/plan_story.py` docstring (the plan.json format)",
        ast.get_docstring(ast.parse(rd("bounce/tools/plan_story.py"))) or "")
    add("`examples/demo/plan.json`", "```json\n" + rd("examples/demo/plan.json").strip() + "\n```")
    try:
        ex = json.loads(rd("videos/lie_hair/plan.json"))
        head = {k: v for k, v in ex.items() if k != "beats"}
        add("A finished video, `videos/lie_hair/plan.json`: top level + its first 3 beats",
            "```json\n" + json.dumps(head, ensure_ascii=False) + "\n" +
            "\n".join(json.dumps(b, ensure_ascii=False) for b in ex["beats"][:3]) + "\n```")
    except (ValueError, KeyError):
        pass
    try:
        cast = subprocess.run([sys.executable, "make_video.py", "cast"], cwd=R, capture_output=True, text=True,
                              timeout=120).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        cast = ""
    add("Cast (`make_video.py cast`)", cast)
    names = lambda d, ext: ", ".join(sorted({p.stem for p in (R / d).glob("*" + ext)}))
    add("Inventories", "\n".join(x for x in [
        "Saved sets (`bounce/render/setlib`): " + names("bounce/render/setlib", ".json"),
        "Faces (`assets/generated/faces`): " + names("assets/generated/faces", ".png"),
        "Sound effects (`assets/sfx`): " + names("assets/sfx", ""),
        "Earlier videos (avoid repeating them): " + ", ".join(sorted(p.name for p in (R / "videos").iterdir() if p.is_dir())),
    ]))
    try:
        pw = json.loads(rd("bounce/core/picture_words.json"))
        rows = [f"- {'/'.join(e['words'])}: {' | '.join(e['need'])}" for e in pw["entries"]]
        add("Picture words (`check` fails a beat whose line names one of these without ANY of its evidence on screen)",
            str(pw.get("_doc", ""))[:700] + "\n\n" + "\n".join(rows))
    except (ValueError, KeyError):
        pass
    add("Lessons from real YouTube retention (`bot/lessons.md`)", lessons())
    return ("## Reference pack (built for this run: everything the steps above tell you to read)\n\n"
            "Every guide and list you need is here, current and complete. Do not open these files again, do not "
            "list or grep the repo or read engine source to find features: use what is documented here.\n\n"
            + "\n".join(parts))


def writer(idea, name, phase):
    return (HERE / "write_prompt.md").read_text().format(idea=idea, name=name, phase=phase) + "\n\n" + pack()


def critic(name):
    sys.path.insert(0, str(HERE))
    from plan_summary import summary
    d = ROOT / "bounce" / "clips" / name
    plan = json.loads((d / "plan.json").read_text())
    return (HERE / "critic.md").read_text().format(name=name, lessons=lessons(), script=(d / "script.txt").read_text(),
                                                   plan=summary(plan))


def parse_review(text):
    """The first JSON object with scores in the answer; total recomputed from the scores."""
    for m in re.finditer(r"\{", text):
        depth = 0
        for j in range(m.start(), len(text)):
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            if depth == 0:
                try:
                    r = json.loads(text[m.start():j + 1])
                except ValueError:
                    break
                if isinstance(r, dict) and isinstance(r.get("scores"), dict):
                    sc = {k: max(0, min(10, int(r["scores"].get(k, 0) or 0))) for k in SCORES}
                    return {"scores": sc, "total": sum(sc.values()), "verdict": str(r.get("verdict", ""))[:500],
                            "fixes": [str(x) for x in (r.get("fixes") or [])][:30]}
                break
    return None


def main():
    cmd = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    if cmd == "draft":
        idea, name = Path(sys.argv[2]).read_text(), sys.argv[3]
        (OUT / "prompt_draft.md").write_text(writer(idea, name, "draft"))
    elif cmd == "critic":
        (OUT / "prompt_critic.md").write_text(critic(sys.argv[2]))
    elif cmd == "final":
        idea, name, rv = Path(sys.argv[2]).read_text(), sys.argv[3], Path(sys.argv[4])
        review = rv.read_text() if rv.exists() else '{"note": "the critic could not run; review your own draft '\
                                                     'against the creative standard as harshly as it would"}'
        msg = (HERE / "final_prompt.md").read_text().format(name=name, review=review)
        (OUT / "prompt_final.md").write_text(msg)
        (OUT / "prompt_final_full.md").write_text(writer(idea, name, "final") + "\n\n" + msg)
    elif cmd == "review":
        r = parse_review(Path(sys.argv[2]).read_text() if Path(sys.argv[2]).exists() else "")
        if not r:
            print("no review in the critic's answer")
            sys.exit(1)
        Path(sys.argv[3]).write_text(json.dumps(r, indent=1, ensure_ascii=False))
        print(f"critic: {r['total']}/100 - {r['verdict']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
