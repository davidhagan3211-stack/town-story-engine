"""Find only the memory entries you need, instead of reading whole files (user, 2026-12-08: "Retrieve only relevant
information when required rather than loading the entire knowledge base into every session").

    python3 memory/recall.py WORD [WORD ...]     best-matching entries (bullets / table rows / paragraphs), with file:line
    python3 memory/recall.py --all WORD ...      also search every other .md file in the repo
    python3 memory/recall.py --check             secret scan of the memory files + CLAUDE.md files (exit 1 on a hit)

Stdlib only, no network, no cost. An entry = one bullet (with its indented lines), one table row or one paragraph.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", "node_modules", ".venv", "bot_out"}
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|sk_[a-f0-9]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AIza[0-9A-Za-z_-]{30,}"
                    r"|ya29\.[0-9A-Za-z_-]{20,}|1//0[0-9A-Za-z_-]{30,}|GOCSPX-[0-9A-Za-z_-]{20,}|\b\d{8,10}:AA[0-9A-Za-z_-]{30,}"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY|xox[abp]-[0-9A-Za-z-]{20,})")


def files(everything):
    fs = sorted((ROOT / "memory").glob("*.md")) + sorted(p for p in ROOT.rglob("CLAUDE.md") if not SKIP & set(p.parts))
    if everything:
        fs += sorted(p for p in ROOT.rglob("*.md") if not SKIP & set(p.parts) and p not in fs)
    return fs


def entries(path):
    head, cur, start = "", [], 0
    for i, line in enumerate(path.read_text(errors="replace").splitlines() + [""], 1):
        new = line.startswith(("#", "- ", "* ", "|")) or re.match(r"\d+\. ", line) or not line.strip()
        if new and cur:
            yield start, head, "\n".join(cur)
            cur = []
        if line.startswith("#"):
            head = line.lstrip("# ").strip()
        elif line.strip() and not line.startswith("|--") and not line.startswith("|---"):
            if not cur:
                start = i
            cur.append(line)


def search(words, everything, top=8):
    words = [w.lower() for w in words]
    hits = []
    for f in files(everything):
        for line, head, text in entries(f):
            low = (head + " " + text).lower()
            c = [len(re.findall(r"\b" + re.escape(w), low)) for w in words]
            n = sum(x > 0 for x in c)
            if n:
                hits.append((n, sum(c), f.relative_to(ROOT), line, head, text))
    hits.sort(key=lambda h: (-h[0], -h[1]))
    for n, _, f, line, head, text in hits[:top]:
        print(f"--- {f}:{line}  [{head}]")
        print(text[:900])
    if not hits:
        print("nothing found; try other words or --all")


def check():
    bad = 0
    for f in files(False):
        for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            if SECRET.search(line):
                print(f"POSSIBLE SECRET {f.relative_to(ROOT)}:{i}")
                bad += 1
    print(f"{bad} possible secret(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "--check":
        check()
    elif a[0] == "--all":
        search(a[1:], True)
    else:
        search(a, False)
