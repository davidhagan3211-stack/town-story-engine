"""A compact, readable summary of a plan.json for the critic (so it doesn't spend turns opening files).

    python bot/plan_summary.py CLIP_DIR      -> prints the summary

One block per beat: the line, the set, who is placed (and their faces/hair states), every action with its word cue,
every shot (size / height / subject / angle / kick / punch / follow), crowds, creatures, props and sounds.
"""
import json
import sys
from pathlib import Path


def _act(d):
    keys = [k for k in d if k not in ("who", "do", "at")]
    extra = " ".join(f"{k}={json.dumps(d[k], ensure_ascii=False)}" for k in keys)
    return f"{d.get('who', '?')}:{d.get('do', '?')}@{d.get('at', 0)}" + (f"({extra})" if extra else "")


def _shot(s):
    bits = [s.get("size", "medium"), s.get("height", "chest"), f"on={json.dumps(s.get('on'), ensure_ascii=False)}"]
    for k in ("az", "move", "kick", "punch", "follow"):
        if k in s:
            bits.append(f"{k}={s[k]}")
    return f"@{s.get('at', 0)} " + " ".join(bits)


def summary(plan):
    out = []
    if plan.get("cover"):
        out.append("COVER (thumbnail only): " + json.dumps(plan["cover"], ensure_ascii=False))
    out.append("CAST: " + json.dumps(plan.get("cast", {}), ensure_ascii=False))
    for i, b in enumerate(plan.get("beats", [])):
        out.append(f"\n[beat {i}] \"{b.get('text', '')}\"  set={b.get('set')}" +
                   (f" look={b['look']}" if b.get("look") else ""))
        if b.get("place"):
            out.append("  place: " + ", ".join(b["place"]))
        for k in ("hair", "bugs", "flying"):
            if b.get(k):
                out.append(f"  {k}: {json.dumps(b[k], ensure_ascii=False)}")
        if b.get("do"):
            out.append("  do: " + "; ".join(_act(d) for d in b["do"]))
        if b.get("shots"):
            out.append("  shots: " + " | ".join(_shot(s) for s in b["shots"]))
        else:
            out.append("  shots: (automatic coverage)")
        for k in ("followers", "turkeys", "props", "signs", "sfx", "life", "bus"):
            if b.get(k):
                v = b[k]
                out.append(f"  {k}: " + (f"{len(v)} x " if isinstance(v, list) else "") +
                           json.dumps(v, ensure_ascii=False)[:300])
    return "\n".join(out)


if __name__ == "__main__":
    print(summary(json.loads((Path(sys.argv[1]) / "plan.json").read_text())))
