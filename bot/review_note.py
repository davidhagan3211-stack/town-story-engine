"""Record the critic's scores with the video (creative standard 2, user 2026-12-08).

    python bot/review_note.py CLIP_DIR DRAFT_REVIEW_JSON

Copies the draft review next to the final one (CLIP_DIR/review_draft.json) and writes
meta.json["review"] = {"draft": total, "final": total, "verdict": "..."} so the Telegram message and the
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
    (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print("critic:", meta["review"])


if __name__ == "__main__":
    main()
