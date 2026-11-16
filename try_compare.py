from copilot.compare import compare_models, format_results
from copilot.llm import Reply


def fake_ask(prompt, system="", max_tokens=0, model=""):
    sizes = {"small-model": (100, 20), "big-model": (100, 60)}
    tokens_in, tokens_out = sizes[model]
    return Reply(text=f"answer from {model}", input_tokens=tokens_in, output_tokens=tokens_out)


results = compare_models("Summarise this.", ["small-model", "big-model"], ask_fn=fake_ask)
for result in results:
    print(result.model, result.input_tokens, result.output_tokens, result.seconds >= 0)
print()
print(format_results(results).splitlines()[0])
print(format_results(results).splitlines()[-1])