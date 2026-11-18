import time
from dataclasses import dataclass

from copilot.llm import ask


@dataclass
class Result:
    model: str
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float


def compare_models(
    prompt: str,
    models: list[str],
    system: str = "",
    max_tokens: int = 400,
    ask_fn=ask,
) -> list[Result]:
    """Send the same prompt to each model, and record the answer, tokens and time."""
    results = []
    for model in models:
        start = time.perf_counter()
        reply = ask_fn(prompt, system=system, max_tokens=max_tokens, model=model)
        elapsed = time.perf_counter() - start
        result = Result(model, reply.text, reply.input_tokens, reply.output_tokens, elapsed)
        results.append(result)
    return results
    


def format_results(results: list[Result]) -> str:
    """Show a short table of the numbers, then each model's answer."""
    lines = [f"{'model':<20} {'in':>6} {'out':>6} {'seconds':>8}"]
    for result in results:
        lines.append(
            f"{result.model:<20} {result.input_tokens:>6} {result.output_tokens:>6} {result.seconds:>8.1f}"
        )
    for result in results:
        lines.append(f"\n--- {result.model} ---\n{result.text}")
    return "\n".join(lines)
