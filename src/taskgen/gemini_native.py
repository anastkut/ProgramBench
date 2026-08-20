"""Native google-genai solver model: the SDK's Chat owns the history, so Gemini's thought
signatures stay on their own parts instead of being encoded into tool-call ids and resent every
turn. Only the transport changes -- parsing, cost, retry and message shape stay LitellmModel's.
"""

import json
import os
import time

from google import genai
from google.genai import types
from litellm.types.utils import ModelResponse
from minisweagent.models.litellm_model import LitellmModel
from minisweagent.models.utils.actions_toolcall import BASH_TOOL


class ChatDesync(RuntimeError):
    """The agent's messages stopped being an append-only extension of what the SDK holds."""


class RateLimited(RuntimeError):
    """A Gemini 429: a per-minute quota that clears on its own, so it retries where 4xx aborts."""


# Google meters input tokens per model per minute and counts cached ones toward it, so a
# long-context solver trips the quota on volume alone. gemini-3.5-flash paid tier 2 is 3M/min.
TOKENS_PER_MINUTE = 2_500_000


def _retry_delay(err: genai.errors.ClientError) -> float:
    """The seconds the server itself asked for, or 0 when it named none."""
    for detail in ((err.details or {}).get("error", {}) or {}).get("details", []):
        if str(detail.get("@type", "")).endswith("RetryInfo"):
            return float(str(detail.get("retryDelay", "0s")).removesuffix("s") or 0)
    return 0.0


def _pause_for(sent: list[tuple[float, int]], estimate: int, now: float) -> float:
    """Seconds to wait so `estimate` more input tokens fit under the trailing minute's quota."""
    window = [(t, n) for t, n in sent if now - t < 60]
    total = sum(n for _, n in window) + estimate
    wait = 0.0
    for t, n in window:  # each call leaves the window a minute after it was made
        if total <= TOKENS_PER_MINUTE:
            break
        total -= n
        wait = 60 - (now - t)
    return max(wait, 0.0)


def _part(msg: dict) -> types.Part:
    if msg["role"] == "tool":
        return types.Part.from_function_response(name="bash", response={"output": msg["content"]})
    return types.Part.from_text(text=msg["content"])


class GeminiNativeModel(LitellmModel):
    # A Gemini 4xx (mistyped model id, bad key) must abort, not absorb ten backoffs; nor may a desync.
    # 429 is the exception, re-raised below as RateLimited so it retries instead of ending the run.
    abort_exceptions = LitellmModel.abort_exceptions + [genai.errors.ClientError, ChatDesync]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Explicit key: a bare Client() prefers GOOGLE_API_KEY and would silently switch backend.
        self._client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], vertexai=False)
        self._chat = None
        self._sent = 0
        self._window: list[tuple[float, int]] = []  # (when, input tokens) per call, for the quota

    def _query(self, messages: list[dict], **kwargs) -> ModelResponse:
        if self._chat is None:
            self._chat = self._client.chats.create(
                model=self.config.model_name.split("/", 1)[-1],  # the SDK wants a bare id, not litellm's prefix
                config=types.GenerateContentConfig(
                    system_instruction=messages[0]["content"],
                    tools=[types.Tool(function_declarations=[BASH_TOOL["function"]])],
                    **self.config.model_kwargs,
                ),
            )
        new = [m for m in messages[self._sent :] if m["role"] in ("user", "tool")]
        if not new:
            raise ChatDesync(f"no new user/tool message since message {self._sent} of {len(messages)}")
        # This turn resends the whole history, so the last turn's input is the size of this one.
        time.sleep(_pause_for(self._window, self._window[-1][1] if self._window else 0, time.monotonic()))
        try:
            reply = self._chat.send_message([_part(m) for m in new])
        except genai.errors.ClientError as e:
            # `send_message` only reads the SDK history and records it after a reply, so resending
            # the same parts on a retry cannot duplicate a turn.
            if e.code == 429:
                # The inherited backoff resends the same prompt into the minute that just filled;
                # wait the server's own delay out first so the retry has quota to land in.
                time.sleep(max(_retry_delay(e), 10.0))
                raise RateLimited(str(e)) from e
            raise
        candidate = reply.candidates[0] if reply.candidates else None
        parts = (candidate.content.parts if candidate and candidate.content else None) or []
        if parts:  # the SDK drops an invalid turn's input too, so leave _sent and resend it next turn
            self._sent = len(messages)
        calls = [
            {"id": f"call_{i}", "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.args or {})}}
            for i, c in enumerate(reply.function_calls or [])
        ]
        # OpenAI semantics, which format_error_template reads: "tool_calls" with none present means truncation.
        truncated = candidate is not None and candidate.finish_reason == "MAX_TOKENS"
        text = "".join(p.text for p in parts if p.text and not p.thought)
        usage = reply.usage_metadata or types.GenerateContentResponseUsageMetadata()
        self._window.append((time.monotonic(), usage.prompt_token_count or 0))
        return ModelResponse(
            model=self.config.model_name,
            choices=[
                {
                    "index": 0,
                    "finish_reason": "length" if truncated else ("tool_calls" if calls else "stop"),
                    "message": {"role": "assistant", "content": text, "tool_calls": calls or None},
                }
            ],
            usage={
                "prompt_tokens": usage.prompt_token_count or 0,
                "completion_tokens": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
                "total_tokens": usage.total_token_count or 0,
                # Gemini bills a repeated prefix it cached at a tenth. Unreported, litellm prices
                # every resent turn at full rate and `--cost-limit` binds on a cost never paid.
                "prompt_tokens_details": {"cached_tokens": usage.cached_content_token_count or 0},
            },
        )
