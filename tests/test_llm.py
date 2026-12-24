"""llm.ask with a fake model reply: normal replies, and replies cut off at max_tokens."""
from types import SimpleNamespace as NS

import pytest

from copilot import llm


def fake_message(stop_reason, blocks, tokens_in=10, tokens_out=5):
    """The parts of a model reply that ask() reads."""
    return NS(stop_reason=stop_reason, content=blocks, usage=NS(input_tokens=tokens_in, output_tokens=tokens_out))


def use_reply(monkeypatch, message):
    monkeypatch.setattr(llm, "call_model", lambda messages, **kwargs: message)


def test_ask_returns_the_text_and_token_counts(monkeypatch):
    use_reply(monkeypatch, fake_message("end_turn", [NS(type="text", text="Hello there.")], 12, 4))
    reply = llm.ask("Say hello")
    assert reply == llm.Reply(text="Hello there.", input_tokens=12, output_tokens=4)


def test_ask_skips_thinking_blocks_and_joins_text_blocks(monkeypatch):
    blocks = [NS(type="thinking", thinking=""), NS(type="text", text="Part one. "), NS(type="text", text="Part two.")]
    use_reply(monkeypatch, fake_message("end_turn", blocks))
    assert llm.ask("question").text == "Part one. Part two."


def test_ask_raises_a_clear_error_when_the_reply_hit_max_tokens(monkeypatch):
    use_reply(monkeypatch, fake_message("max_tokens", [NS(type="text", text="The answer was cut o")]))
    with pytest.raises(llm.LLMError, match=r"cut off at max_tokens=700\. Try a higher max_tokens"):
        llm.ask("question", max_tokens=700)


def test_ask_reports_the_default_limit_when_none_was_given(monkeypatch):
    use_reply(monkeypatch, fake_message("max_tokens", [NS(type="text", text="partial")]))
    with pytest.raises(llm.LLMError, match=f"max_tokens={llm.DEFAULT_MAX_TOKENS}"):
        llm.ask("question")


def test_ask_raises_even_when_thinking_used_up_the_whole_limit(monkeypatch):
    """No visible text at all, only thinking: still reported as a cut-off, not returned as an empty reply."""
    use_reply(monkeypatch, fake_message("max_tokens", [NS(type="thinking", thinking="")]))
    with pytest.raises(llm.LLMError, match="cut off"):
        llm.ask("question", max_tokens=50)


def test_other_stop_reasons_are_not_treated_as_cut_off(monkeypatch):
    for reason in ("end_turn", "stop_sequence", "tool_use"):
        use_reply(monkeypatch, fake_message(reason, [NS(type="text", text="ok")]))
        assert llm.ask("question").text == "ok"
