import json

from dataclasses import dataclass
from copilot.llm import call_model

class AgentError(Exception):
    """Raised when the agent cannot be called or its reply is unusable."""

@dataclass
class AgentResult:  
    text: str
    steps: int  
    input_tokens: int
    output_tokens: int

SYSTEM = (
    "You help an engineering manager apply for a job. Use the tools to get facts, "
    "and use only those facts. Never invent anything about the person. "
    "If a tool returns an error, say so and carry on without it."
)

def run_tool(tool_name: str, tool_input: dict, registry: dict) -> str:
    """Run one tool by name, and return its result as text for the model."""
    # TODO 1: look the tool up in the registry by name. If there is no such tool, return an
    #   error message as JSON text, and do not crash.
    #   Hint 1: registry.get(name) gives None when the name is missing.
    #   Sample input:  run_tool("nope", {}, REGISTRY)
    #   Sample output: '{"error": "unknown tool \'nope\'"}'
   

    # TODO 2: call the tool with the model's arguments, and return its result as JSON text.
    #   Hint 1: function(**tool_input) turns a dictionary into keyword arguments.
    #   json.dumps turns the result into text.
    #   Sample input:  run_tool("score_fit", {"jd_path": "data/jd.txt"}, REGISTRY)
    #   Sample output: '{"fit_percent": 26, "missing_keywords": ["kubernetes", "terraform"]}'
    tool = registry.get(tool_name)
    
    # TODO 3: if the tool raises any error, do not crash. Return the error as JSON text, so the
    #   model can see what went wrong.
    #   Hint 1: try / except Exception as err, around the call from TODO 2. The text of
    #   the error is f"{type(err).__name__}: {err}".
    #   Sample input:  run_tool("boom", {}, REGISTRY)    (that tool divides by zero)
    #   Sample output: '{"error": "ZeroDivisionError: division by zero"}'
    if not tool:
        return json.dumps({"error": f"unknown tool '{tool_name}'"})
    try:
        function = tool(**tool_input)
        return json.dumps(function)
    except Exception as err:
        return json.dumps({"error": f"{type(err).__name__}: {err}"})    

def run_agent(
    goal: str,
    registry: dict,
    tools: list[dict],
    call=call_model,
    max_steps: int = 6,
) -> AgentResult:
    """Let the model use tools until it gives a final answer."""
    # TODO 4: start the conversation with one user message that holds the goal, and set
    #   two counters for the tokens to 0.
    #   Hint 1: a message is a dictionary with "role" and "content".
    #   Sample input:  run_agent("Check data/jd.txt", ...)
    #   Sample output (the start): messages = [{"role": "user", "content": "Check data/jd.txt"}]
    # TODO 5: loop at most max_steps times. In each step, ask the model, and add its token
    #   counts to your counters.
    #   Hint 1: for step in range(1, max_steps + 1), then
    #   reply = call(messages, system=SYSTEM, tools=tools, max_tokens=1500).
    #   reply.usage.input_tokens and reply.usage.output_tokens hold the counts.
    #   Sample: step 1: reply.usage.input_tokens is 10, so the counter is 10.
    #           step 2 adds another 10, so the counter is 20.
    # TODO 6: if the model did not ask for a tool (reply.stop_reason is not "tool_use"), join
    #   the text of its reply, and return an AgentResult.
    #   Hint 1: the same join as in ask(), over the blocks whose type is "text".
    #   Sample input:  reply.content = [text block: "Fit is 26 percent."], on step 2
    #   Sample output: AgentResult(text="Fit is 26 percent.", steps=2, input_tokens=20, output_tokens=10)
    # TODO 7: otherwise, run every tool the model asked for, and make one tool_result for each.
    #   Hint 1: loop over reply.content, for the blocks whose type is "tool_use".
    #   block.id, block.name and block.input are what you need.
    #   Sample input:  a block with id "t1", name "score_fit", input {"jd_path": "data/jd.txt"}
    #   Sample output: {"type": "tool_result", "tool_use_id": "t1", "content": '{"fit_percent": 26, ...}'}
    # TODO 8: add the model's reply to the messages as an assistant message, and then the
    #   results as a user message.
    #   Hint 1: the assistant message's content is reply.content itself.
    #   The user message's content is the list of results from TODO 7.
    #   Sample: messages grows from 1 item to 3: the goal, the assistant's tool request,
    #   and the user's tool result.
    # TODO 9: if the loop ends without a final answer, raise AgentError.
    #   Hint 1: the code after the for loop is only reached when no step returned.
    #   Sample input:  max_steps=3, and a model that always asks for a tool
    #   Sample output: AgentError: The agent did not finish in 3 steps.
    
    messages = [{"role": "user", "content": goal}]
    input_tokens = 0
    output_tokens = 0

    for step in range(1, max_steps + 1):
        reply = call(messages, system=SYSTEM, tools=tools, max_tokens=1500)
        input_tokens += reply.usage.input_tokens
        output_tokens += reply.usage.output_tokens

        if reply.stop_reason != "tool_use":
            text = "".join(block.text for block in reply.content if block.type == "text")
            return AgentResult(text=text, steps=step, input_tokens=input_tokens, output_tokens=output_tokens)

        tool_results = []
        for block in reply.content:
            if block.type == "tool_use":
                tool_result = run_tool(block.name, block.input, registry)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": tool_result})

        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": tool_results})

    raise AgentError(f"The agent did not finish in {max_steps} steps.")

