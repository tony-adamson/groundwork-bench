#!/usr/bin/env python3
"""Parse an `omp -p --mode json` event stream and write a bench usage sidecar.

Dedup rule: omp repeats the same per-message usage object across
message_start (zero placeholder), message_end, turn_end and agent_end for one
assistant message -- summing all of them double-counts. Only the terminal
`agent_end` event (`"isTerminal": true`) lists each message exactly once (the
final, deduplicated conversation state), so it is the only source used here.

Verified event type names for one user turn: session, advisor_cost_changed,
agent_start, turn_start, message_start (x2), message_update (many, no usage),
message_end (x2), turn_end, agent_end.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _sum_usage(events: list[dict]) -> dict | None:
    agent_end = None
    for event in events:
        if event.get("type") == "agent_end":
            agent_end = event  # last one wins if the stream somehow has more than one

    if agent_end is None:
        return None

    cost = 0.0
    input_tokens = 0
    output_tokens = 0
    cache_read_tokens = 0
    reasoning_tokens = 0
    turns = 0
    for message in agent_end.get("messages", []):
        if message.get("role") != "assistant":
            continue
        usage = message.get("usage")
        if not usage:
            continue
        turns += 1
        cost += (usage.get("cost") or {}).get("total") or 0
        input_tokens += usage.get("input") or 0
        output_tokens += usage.get("output") or 0
        cache_read_tokens += usage.get("cacheRead") or 0
        reasoning_tokens += usage.get("reasoningTokens") or 0

    if turns == 0:
        return None
    return {
        "cost_usd": round(cost, 6),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_read_tokens": cache_read_tokens,
        "reasoning_tokens": reasoning_tokens,
        "turns": turns,
    }


def parse_stream(text: str) -> dict | None:
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # tolerate stray non-JSON lines; best-effort parser
    return _sum_usage(events)


def main() -> None:
    if len(sys.argv) != 3:
        print("usage: omp_usage.py <stream-file> <output-file>", file=sys.stderr)
        raise SystemExit(2)
    stream_path, output_path = Path(sys.argv[1]), Path(sys.argv[2])
    usage = parse_stream(stream_path.read_text(errors="replace"))
    if usage is None:
        return  # no terminal event found (e.g. omp crashed mid-stream); no sidecar
    output_path.write_text(json.dumps(usage))


if __name__ == "__main__":
    main()
