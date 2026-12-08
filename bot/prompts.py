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


def writer(idea, name, phase):
    return (HERE / "write_prompt.md").read_text().format(idea=idea, name=name, phase=phase)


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
