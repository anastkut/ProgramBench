"""The native Gemini adapter, transport faked. No network, no Docker.

The seam is `client.models.generate_content`, one level BELOW `chats.send_message`, so the
SDK's real history handling is what runs -- mocking the chat itself would test nothing.
"""

import pytest
from google.genai import types
from minisweagent.exceptions import FormatError

from taskgen.gemini_native import GeminiNativeModel

TASK = "reimplement the executable"


def _paper_format_error_template() -> str:
    from minisweagent.config import get_config_from_spec
    from minisweagent.run.benchmarks import programbench as runner

    return get_config_from_spec(str(runner.DEFAULT_CONFIG_FILE))["model"]["format_error_template"]


def _reply(signature: bytes, command: str) -> types.GenerateContentResponse:
    """One tool-calling turn whose function_call part carries a native thought signature."""
    part = types.Part(
        function_call=types.FunctionCall(name="bash", args={"command": command}), thought_signature=signature
    )
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=[part]), finish_reason="STOP")],
        usage_metadata=types.GenerateContentResponseUsageMetadata(prompt_token_count=10, candidates_token_count=5),
    )


def test_two_sequential_tool_calls_keep_native_thought_signatures(monkeypatch):
    """The SDK's Chat keeps each signature on its own part, so turn 2 must carry turn 1's
    signature while the adapter resends nothing the SDK already holds."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model = GeminiNativeModel(model_name="gemini/gemini-3.5-flash", cost_tracking="ignore_errors")
    sent = []

    def fake_generate_content(*, model, contents, config):
        sent.append(contents)
        return _reply(f"sig-{len(sent)}".encode(), f"echo {len(sent)}")

    monkeypatch.setattr(model._client.models, "generate_content", fake_generate_content)

    messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": TASK}]
    first = model.query(messages)
    assert first["extra"]["actions"] == [{"command": "echo 1", "tool_call_id": "call_0"}]

    messages = [*messages, first, {"role": "tool", "tool_call_id": "call_0", "content": "<returncode>0</returncode>"}]
    second = model.query(messages)
    assert second["extra"]["actions"] == [{"command": "echo 2", "tool_call_id": "call_0"}]

    # Turn 1's signature reached turn 2 -- only the SDK-owned history can put it there.
    assert [p.thought_signature for c in sent[1] for p in (c.parts or []) if p.thought_signature] == [b"sig-1"]
    # The adapter sent only the new observation; the task prompt was not resent.
    assert sent[1][-1].parts[0].function_response.response == {"output": "<returncode>0</returncode>"}
    assert sum(p.text == TASK for c in sent[1] for p in (c.parts or [])) == 1


def test_a_turn_with_no_tool_call_is_not_reported_as_truncated(monkeypatch):
    """The paper's format_error_template reads finish_reason=="tool_calls" with no calls present as
    a max_tokens cutoff. Reporting "tool_calls" for a turn that merely talked would tell the model
    to shorten its answer instead of to use the bash tool.
    """
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model = GeminiNativeModel(
        model_name="gemini/gemini-3.5-flash",
        cost_tracking="ignore_errors",
        format_error_template=_paper_format_error_template(),
    )
    chatty = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[types.Part.from_text(text="let me think")]),
                finish_reason="STOP",
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(prompt_token_count=10, candidates_token_count=5),
    )
    monkeypatch.setattr(model._client.models, "generate_content", lambda **kw: chatty)

    with pytest.raises(FormatError) as excinfo:
        model.query([{"role": "system", "content": "sys"}, {"role": "user", "content": TASK}])

    persisted = excinfo.value.messages[0]["extra"]["response"]["choices"][0]
    assert persisted["finish_reason"] == "stop"
    assert "output token limit" not in excinfo.value.messages[0]["content"]
    assert "bash" in excinfo.value.messages[0]["content"]


def test_a_429_retries_where_other_client_errors_abort(monkeypatch):
    """A rate limit is a per-minute quota with a retry-after, so it must retry; every other
    ClientError aborts the run."""
    from google.genai import errors

    from taskgen.gemini_native import RateLimited

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model = GeminiNativeModel(model_name="gemini/gemini-3.5-flash", cost_tracking="ignore_errors")
    messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": TASK}]

    def raise_with(code: int, status: str):
        def fake(*, model, contents, config):
            raise errors.ClientError(code, {"error": {"code": code, "status": status, "message": "x"}}, None)

        return fake

    monkeypatch.setattr(model._client.models, "generate_content", raise_with(429, "RESOURCE_EXHAUSTED"))
    with pytest.raises(RateLimited):
        model._query(messages)
    # Retryable means "not in abort_exceptions": the inherited backoff only sees what is absent there.
    assert not isinstance(RateLimited("x"), tuple(GeminiNativeModel.abort_exceptions))

    model._chat = None
    monkeypatch.setattr(model._client.models, "generate_content", raise_with(404, "NOT_FOUND"))
    with pytest.raises(errors.ClientError):
        model._query(messages)


def test_a_cached_prefix_is_billed_at_the_cache_rate(monkeypatch):
    """Gemini bills the cached prefix at a tenth and reports it only in usage metadata, and
    `--cost-limit` ends the run on that figure, so the field must reach the cost calculation."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model = GeminiNativeModel(model_name="gemini/gemini-3.5-flash")

    def reply_with(cached: int):
        def fake(*, model, contents, config):
            return types.GenerateContentResponse(
                candidates=[
                    types.Candidate(
                        content=types.Content(role="model", parts=[types.Part.from_text(text="done")]),
                        finish_reason="STOP",
                    )
                ],
                usage_metadata=types.GenerateContentResponseUsageMetadata(
                    prompt_token_count=300_000, cached_content_token_count=cached, candidates_token_count=1_000
                ),
            )

        return fake

    monkeypatch.setattr(model._client.models, "generate_content", reply_with(280_000))
    messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": TASK}]
    hit = model._query(messages)
    assert hit.usage.prompt_tokens_details.cached_tokens == 280_000

    model._chat, model._sent = None, 0
    monkeypatch.setattr(model._client.models, "generate_content", reply_with(0))
    miss = model._query(messages)
    # The cost cap reads exactly this number: 90% off the 280k that Google did not re-read.
    assert model._calculate_cost(miss)["cost"] > model._calculate_cost(hit)["cost"] * 4


def test_the_trailing_minute_stays_under_the_input_token_quota():
    """Google's limit is input tokens per minute, so a big-context run trips it on volume alone --
    and the inherited backoff resends the same prompt into the minute that just filled.
    """
    from taskgen.gemini_native import TOKENS_PER_MINUTE, _pause_for

    quiet = [(0.0, 500_000)]
    assert _pause_for(quiet, 500_000, now=1.0) == 0  # 1M in the window, nothing to wait for

    full = [(0.0, TOKENS_PER_MINUTE)]
    assert _pause_for(full, 400_000, now=10.0) == 50  # the oldest call clears the window at t=60

    assert _pause_for([], 400_000, now=0.0) == 0  # a first call never waits


def test_a_429_waits_the_delay_the_server_asked_for(monkeypatch):
    """Retrying inside the same blown minute earns another 429 and burns an attempt."""
    from google.genai import errors

    from taskgen.gemini_native import RateLimited, _retry_delay

    body = {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "quota",
            "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7s"}],
        }
    }
    assert _retry_delay(errors.ClientError(429, body, None)) == 7.0
    assert _retry_delay(errors.ClientError(429, {"error": {"code": 429}}, None)) == 0.0

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model = GeminiNativeModel(model_name="gemini/gemini-3.5-flash", cost_tracking="ignore_errors")
    slept = []
    monkeypatch.setattr("taskgen.gemini_native.time.sleep", slept.append)

    def raise_429(*, model, contents, config):
        raise errors.ClientError(429, body, None)

    monkeypatch.setattr(model._client.models, "generate_content", raise_429)
    with pytest.raises(RateLimited):
        model._query([{"role": "system", "content": "sys"}, {"role": "user", "content": TASK}])
    assert max(slept) >= 7.0
