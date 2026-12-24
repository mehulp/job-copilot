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
   

    tool = registry.get(tool_name)
    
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

