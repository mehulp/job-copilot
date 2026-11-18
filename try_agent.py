from types import SimpleNamespace as NS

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

print("--- run_tool on its own")
print(run_tool("score_fit", {"jd_path": "data/jd.txt"}, REGISTRY))
print(run_tool("nope", {}, REGISTRY))
print(run_tool("boom", {}, REGISTRY))
print(run_tool("score_fit", {"wrong": 1}, REGISTRY))

print("--- a scripted conversation: one tool call, then a final answer")
script = [
    reply("tool_use", [text_block("Let me check."), tool_call("t1", "score_fit", {"jd_path": "data/jd.txt"})]),
    reply("end_turn", [text_block("Fit is 26 percent. Missing: kubernetes, terraform.")]),
]
sizes = []


def fake_call(messages, system="", tools=None, max_tokens=0):
    sizes.append(len(messages))
    return script.pop(0)


result = run_agent("Check data/jd.txt", REGISTRY, tools=[], call=fake_call)
print(result.text)
print(result.steps, "steps |", result.input_tokens, "in,", result.output_tokens, "out")
print("messages sent at each step:", sizes)

print("--- a model that never stops")


def endless(messages, system="", tools=None, max_tokens=0):
    return reply("tool_use", [tool_call("t", "score_fit", {"jd_path": "x"})])


try:
    run_agent("loop", REGISTRY, tools=[], call=endless, max_steps=3)
except AgentError as err:
    print("AgentError:", err)