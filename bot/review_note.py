"""Record the critic's scores with the video (creative standard 2, user 2026-12-08).

    python bot/review_note.py CLIP_DIR DRAFT_REVIEW_JSON

Copies the draft review next to the final one (CLIP_DIR/review_draft.json) and writes
meta.json["review"] = {"draft": total, "final": total, "verdict": "..."} and meta.json["claude"] (the usage
of every Claude pass, from usage.jsonl) so the Telegram message and the
retention lessons can show how the critic rated it. Never fails the production.
"""
import json
import shutil
import sys
from pathlib import Path


def total(r):
    if not isinstance(r, dict):
        return None
    s = r.get("scores") or {}
    t = r.get("total")
    if not isinstance(t, (int, float)) and s:
        t = sum(v for v in s.values() if isinstance(v, (int, float)))
    return int(t) if isinstance(t, (int, float)) else None


def usage(p):
    """Sum of bot/claude_pass.py's records: what the writing really used (the bot runs on the user's plan)."""
    try:
        recs = [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]
    except (OSError, ValueError):
        return {}
    tok = sum(r.get(k, 0) or 0 for r in recs for k in ("input", "cache_write", "cache_read", "output"))
    return {"passes": [r["pass"] for r in recs], "turns": sum(r.get("turns") or 0 for r in recs),
            "minutes": round(sum(r.get("seconds") or 0 for r in recs) / 60, 1), "tokens": tok,
            "output_tokens": sum(r.get("output", 0) or 0 for r in recs),
            "cost_equiv_usd": round(sum(r.get("cost_equiv_usd") or 0 for r in recs), 2)}


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return None


def main():
    d, draft_p = Path(sys.argv[1]), sys.argv[2]
    draft, final = load(draft_p), load(d / "review.json")
    if draft is not None and Path(draft_p).resolve() != (d / "review_draft.json").resolve():
        shutil.copyfile(draft_p, d / "review_draft.json")
    meta = load(d / "meta.json") or {}
    meta["review"] = {"draft": total(draft), "final": total(final),
                      "verdict": (final or {}).get("verdict", "")[:300]}
    meta["claude"] = usage(d / "usage.jsonl")
    (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print("critic:", meta["review"])


if __name__ == "__main__":
    main()
