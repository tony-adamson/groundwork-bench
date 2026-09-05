"""Unit tests for the omp usage-stream parser (scripts/omp_usage.py)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import omp_usage  # noqa: E402


def _usage(cost_total, input_tokens=0, output_tokens=0, cache_read=0, reasoning=0):
    return {
        "input": input_tokens,
        "output": output_tokens,
        "cacheRead": cache_read,
        "cacheWrite": 0,
        "totalTokens": input_tokens + output_tokens,
        "reasoningTokens": reasoning,
        "cost": {
            "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0,
            "total": cost_total,
        },
    }


def _assistant_message(usage):
    return {"role": "assistant", "content": [{"type": "text", "text": "ok"}], "usage": usage}


def test_parse_stream_sums_distinct_messages_only():
    # Two distinct assistant messages, each with its real usage repeated
    # across message_start (zero placeholder), message_end and turn_end --
    # the duplication observed in a real omp --mode json run -- followed by
    # one terminal agent_end that lists both messages exactly once.
    msg1_usage = _usage(0.01, input_tokens=100, output_tokens=10, cache_read=5, reasoning=2)
    msg2_usage = _usage(0.02, input_tokens=200, output_tokens=20, cache_read=10, reasoning=4)
    zero_usage = _usage(0)

    lines = [
        {"type": "session"},
        {"type": "agent_start"},
        {"type": "turn_start"},
        {"type": "message_start", "message": _assistant_message(zero_usage)},
        {"type": "message_end", "message": _assistant_message(msg1_usage)},
        {"type": "turn_end", "message": _assistant_message(msg1_usage)},
        {"type": "turn_start"},
        {"type": "message_start", "message": _assistant_message(zero_usage)},
        {"type": "message_end", "message": _assistant_message(msg2_usage)},
        {"type": "turn_end", "message": _assistant_message(msg2_usage)},
        {
            "type": "agent_end",
            "messages": [_assistant_message(msg1_usage), _assistant_message(msg2_usage)],
            "isTerminal": True,
        },
    ]
    stream = "\n".join(json.dumps(line) for line in lines)

    result = omp_usage.parse_stream(stream)

    assert result == {
        "cost_usd": 0.03,
        "input_tokens": 300,
        "output_tokens": 30,
        "cache_read_tokens": 15,
        "reasoning_tokens": 6,
        "turns": 2,
    }
