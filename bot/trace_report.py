"""Where did a Claude pass's tokens go? Reads a --trace file from bot/claude_pass.py (stream-json) and prints:
turns, context size per turn, every tool call (files read + how often, Bash commands, writes) and the biggest tool
outputs, which every later turn carries again.      python3 bot/trace_report.py bot_out/trace_draft.jsonl
"""
import json
import sys
from collections import Counter


def short(x, n=90):
    x = " ".join(str(x).split())
    return x if len(x) <= n else x[:n - 3] + "..."


def main(path):
    msgs, seen, results, calls = [], set(), [], []
    for line in open(path):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message") or {}
        if e.get("type") == "assistant":
            mid = m.get("id")
            for c in m.get("content") or []:
                if c.get("type") == "tool_use":
                    calls.append((len(msgs) if mid not in seen else len(msgs) - 1, c.get("name"), c.get("input") or {}, c.get("id")))
            if mid not in seen:
                seen.add(mid)
                u = m.get("usage") or {}
                msgs.append({"ctx": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
                             "new": u.get("cache_creation_input_tokens", 0) + u.get("input_tokens", 0), "out": u.get("output_tokens", 0)})
        elif e.get("type") == "user":
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    body = c.get("content")
                    body = body if isinstance(body, str) else json.dumps(body)
                    results.append((c.get("tool_use_id"), len(body)))
    size = dict(results)
    print(f"model calls (turns): {len(msgs)}")
    if msgs:
        print(f"context at turn 1: {msgs[0]['ctx']:,} tokens; last turn: {msgs[-1]['ctx']:,}; summed over all turns: "
              f"{sum(x['ctx'] for x in msgs):,}; output: {sum(x['out'] for x in msgs):,}")
        print("context per turn:", " ".join(f"{x['ctx'] // 1000}k" for x in msgs))
    tools = Counter(n for _, n, _, _ in calls)
    print("tool calls:", dict(tools))
    reads = Counter()
    for _, n, i, _ in calls:
        if n == "Read":
            reads[i.get("file_path", "?").split("/bounce/")[-1] + (f" @{i.get('offset')}" if i.get("offset") else "")] += 1
    if reads:
        print("files read (times):")
        for f, k in reads.most_common():
            print(f"  {k}x {f}")
    print("all calls (turn, tool, what, result chars):")
    for t, n, i, tid in calls:
        what = i.get("file_path") or i.get("command") or i.get("pattern") or i.get("path") or ""
        print(f"  t{t:<3} {n:<6} {short(what)}  [{size.get(tid, 0):,}]")
    big = sorted(((size.get(tid, 0), n, short(i.get("file_path") or i.get("command") or "", 70)) for _, n, i, tid in calls), reverse=True)[:8]
    print("largest tool outputs (chars, carried by every later turn):")
    for s, n, w in big:
        print(f"  {s:>8,}  {n} {w}")


if __name__ == "__main__":
    main(sys.argv[1])
