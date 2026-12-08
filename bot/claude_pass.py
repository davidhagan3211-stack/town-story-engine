"""Run one Claude Code pass of the daily-short bot and record what it really used (user, 2026-12-08: "Optimise the
four Claude passes ... I am already experiencing Claude usage limits ... Compare actual usage before and after").

    python bot/claude_pass.py PASS PROMPT_FILE [--turns N] [--resume SESSION_FILE] [--save-session SESSION_FILE]
                              [--model M] [--tools "Read,Glob"] [--result OUT_TXT]

Runs `claude -p` with JSON output, prints the answer's last lines (and writes the whole answer to --result),
appends one line to bot_out/usage.jsonl: pass, turns, seconds, input / cache-write / cache-read / output tokens,
and the API-equivalent cost Claude Code reports (a measure of usage only: the bot runs on the user's subscription,
nothing is billed). --resume continues an earlier session (the writer keeps everything it already read).
Exit 0 = Claude finished; 1 = an error (the answer is still printed); 2 = it never started.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

USAGE = Path("bot_out/usage.jsonl")


def record(name, d, secs, prior=0.0):
    u = d.get("usage") or {}
    rec = {"pass": name, "turns": d.get("num_turns"), "seconds": round(secs),
           "input": u.get("input_tokens", 0), "cache_write": u.get("cache_creation_input_tokens", 0),
           "cache_read": u.get("cache_read_input_tokens", 0), "output": u.get("output_tokens", 0),
           "cost_equiv_usd": round(max(0.0, float(d.get("total_cost_usd") or 0) - prior), 4),
           "models": sorted((d.get("modelUsage") or {}).keys()), "error": bool(d.get("is_error"))}
    USAGE.parent.mkdir(exist_ok=True)
    with USAGE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("prompt_file")
    ap.add_argument("--turns", default="200")
    ap.add_argument("--resume")
    ap.add_argument("--save-session")
    ap.add_argument("--model")
    ap.add_argument("--tools")
    ap.add_argument("--result")
    ap.add_argument("--drop", help="tools to remove from the session, e.g. WebFetch,WebSearch,Task")
    ap.add_argument("--trace")      # every message (stream-json): tool calls, files read, context per turn
    a = ap.parse_args()
    cmd = ["claude", "-p", Path(a.prompt_file).read_text(), "--max-turns", a.turns]
    cmd += ["--output-format", "stream-json", "--verbose"] if a.trace else ["--output-format", "json"]
    if a.tools is not None:
        # headless: tools outside --allowedTools are refused (nobody can approve them)
        cmd += ["--allowedTools", a.tools] if a.tools else ["--disallowedTools", "Bash,Edit,Write,Read,Glob,Grep,"
                                                             "WebFetch,WebSearch,Task,NotebookEdit"]
    else:
        cmd += ["--dangerously-skip-permissions"] + (["--disallowedTools", a.drop] if a.drop else [])
    if a.model:
        cmd += ["--model", a.model]
    prior = 0.0
    if a.resume:
        sid = Path(a.resume).read_text().strip() if Path(a.resume).exists() else ""
        if sid:
            cmd += ["--resume", sid]
            # a resumed session reports its cumulative cost: count only this pass (measured 2026-12-08)
            pc = Path(a.resume + ".cost")
            prior = float(pc.read_text()) if pc.exists() else 0.0
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    secs = time.time() - t0
    d = {}
    if a.trace:
        Path(a.trace).write_text(r.stdout)
    for line in reversed(r.stdout.strip().splitlines()):    # json: one line; stream-json: the "result" event is last
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type", "result") == "result":
            break
        d = {}
    text = d.get("result") or r.stdout or ""
    if not d:
        text += "\n" + (r.stderr or "")[-2000:]
    if a.result:
        Path(a.result).write_text(text)
    if a.save_session and d.get("session_id"):
        Path(a.save_session).write_text(d["session_id"])
        Path(a.save_session + ".cost").write_text(str(d.get("total_cost_usd") or 0))
    rec = record(a.name, d, secs, prior)
    print("\n".join(text.strip().splitlines()[-6:]))
    print("usage:", json.dumps(rec))
    if not d.get("num_turns"):                  # never started (e.g. the session to resume was not found)
        sys.exit(2)
    sys.exit(0 if not d.get("is_error") and r.returncode == 0 else 1)


if __name__ == "__main__":
    main()
