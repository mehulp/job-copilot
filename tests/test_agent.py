"""The tool-using agent loop, with a scripted model (was try_agent.py)."""
import json
from types import SimpleNamespace as NS

import pytest

from copilot.agent import AgentError, run_agent, run_tool


def text_block(text):
    return NS(type="text", text=text)


def tool_call(call_id, name, tool_input):
    return NS(type="tool_use", id=call_id, name=name, input=tool_input)


def reply(stop_reason, blocks, tokens_in=10, tokens_out=5):
    return NS(stop_reason=stop_reason, content=blocks, usage=NS(input_tokens=tokens_in, output_tokens=tokens_out))


REGISTRY = {
    "score_fit": lambda jd_path: {"fit_percent": 26, "missing_keywords": ["kubernetes", "terraform"]},
    "boom": lambda: 1 / 0,
}


def test_run_tool_returns_json_text():
    result = json.loads(run_tool("score_fit", {"jd_path": "data/sample/jd.txt"}, REGISTRY))
    assert result == {"fit_percent": 26, "missing_keywords": ["kubernetes", "terraform"]}


def test_run_tool_turns_every_failure_into_an_error_the_model_can_read():
    assert json.loads(run_tool("nope", {}, REGISTRY)) == {"error": "unknown tool 'nope'"}
    assert json.loads(run_tool("boom", {}, REGISTRY)) == {"error": "ZeroDivisionError: division by zero"}
    assert "TypeError" in json.loads(run_tool("score_fit", {"wrong": 1}, REGISTRY))["error"]


def test_agent_runs_a_tool_then_gives_the_final_answer():
    script = [
        reply("tool_use", [text_block("Let me check."), tool_call("t1", "score_fit", {"jd_path": "x"})]),
        reply("end_turn", [text_block("Fit is 26 percent. Missing: kubernetes, terraform.")]),
    ]
    sizes = []
    seen_results = []

    def fake_call(messages, system="", tools=None, max_tokens=0):
        sizes.append(len(messages))
        if len(messages) == 3:
            seen_results.append(messages[2]["content"][0])
        return script.pop(0)

    result = run_agent("Check the job", REGISTRY, tools=[], call=fake_call)
    assert result.text.startswith("Fit is 26 percent")
    assert (result.steps, result.input_tokens, result.output_tokens) == (2, 20, 10)
    assert sizes == [1, 3]  # the goal, then goal + tool request + tool result
    assert seen_results[0]["type"] == "tool_result" and seen_results[0]["tool_use_id"] == "t1"
    assert json.loads(seen_results[0]["content"])["fit_percent"] == 26


def test_agent_stops_a_model_that_never_finishes():
    def endless(messages, system="", tools=None, max_tokens=0):
        return reply("tool_use", [tool_call("t", "score_fit", {"jd_path": "x"})])

    with pytest.raises(AgentError, match="did not finish in 3 steps"):
        run_agent("loop", REGISTRY, tools=[], call=endless, max_steps=3)
