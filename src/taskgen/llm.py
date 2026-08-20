"""Shared handling for the two stages that ask a model for JSON: `preflight` and `judge`."""

import json
import os
import re
from contextlib import suppress

# Imported for its side effect: it loads the API keys from mini-swe-agent's global .env, the same
# source every other stage reads. Silenced because its startup banner is written to stdout.
os.environ.setdefault("MSWEA_SILENT_STARTUP", "1")
import minisweagent  # noqa: F401


def parse_json_reply(content: str | None) -> dict:
    """A model's JSON reply as a dict, tolerating prose around it, and never raising.

    Told to return only JSON, a model routinely reasons first and fences the object at the end;
    reading only the start of the reply loses an answer that is there.
    """
    text = (content or "").strip()
    for candidate in _json_candidates(text):
        with suppress(json.JSONDecodeError):
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
    return {"error": "unparseable model response", "raw": text[:500]}


def _json_candidates(text: str) -> list[str]:
    """The whole reply, then each fenced block, then each brace-balanced span — last first."""
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    spans, depth, start = [], 0, -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                spans.append(text[start : i + 1])
    return [text, *reversed(fenced), *reversed(spans)]


def call_cost(response) -> float:
    """What the call cost, or 0.0 — an unknown model price is not worth failing a run over."""
    import litellm

    with suppress(Exception):
        return float(litellm.completion_cost(completion_response=response) or 0.0)
    return 0.0
