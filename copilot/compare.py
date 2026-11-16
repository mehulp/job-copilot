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
    # TODO 3: loop over the models
    #   Hint 1: results = [] before the loop, and return results after it.
    #   Sample input:  compare_models("Summarise this.", ["small-model", "big-model"], ask_fn=fake_ask)
    #   Sample output: a list of 2 Result objects, one per model, in the same order
    # TODO 4: for each model, measure how long ask_fn takes
    #   Hint 1: start = time.perf_counter() before the call, and
    #   time.perf_counter() - start after it.
    #   Sample: start = 1052.31, after the call 1054.15 -> seconds = 1.84
    #   (with fake_ask it is almost 0.0)
    # TODO 5: call ask_fn with the prompt, system, max_tokens and model, and append a Result
    #   built from the reply
    #   Hint 1: reply.text, reply.input_tokens and reply.output_tokens are the three fields you need.
    #   Sample input:  reply = Reply(text="answer from small-model", input_tokens=100, output_tokens=20)
    #   Sample output: Result(model="small-model", text="answer from small-model",
    #                         input_tokens=100, output_tokens=20, seconds=0.0)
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
    # TODO 6: build the lines: a header (model, in, out, seconds), then a row for each result
    #   Hint 1: f-string alignment: {value:<20} left-aligns in 20 spaces, {value:>6} right-aligns
    #   in 6, and {value:>8.1f} right-aligns a number with one decimal.
    #   Sample input:  the two Results from TODO 5 (small-model and big-model)
    #   Sample output (the lines list so far):
    #     model                    in    out  seconds
    #     small-model             100     20      0.0
    #     big-model               100     60      0.0
    # TODO 7: after the table, add each model's answer under a line like "--- model ---"
    #   Hint 1: start each block with a blank line, using "\n" inside the f-string.
    #   Sample output (one more item per model):
    #     "\n--- small-model ---\nanswer from small-model"
    # TODO 8: join the lines with "\n" and return the result
    #   Hint 1: "\n".join(lines)
    #   Sample: ["header", "row 1", "row 2"] -> "header\nrow 1\nrow 2"
    lines = [f"{'model':<20} {'in':>6} {'out':>6} {'seconds':>8}"]
    for result in results:
        lines.append(
            f"{result.model:<20} {result.input_tokens:>6} {result.output_tokens:>6} {result.seconds:>8.1f}"
        )
    for result in results:
        lines.append(f"\n--- {result.model} ---\n{result.text}")
    return "\n".join(lines)
