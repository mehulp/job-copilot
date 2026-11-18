from copilot.cost import CachedAsk, Spend, estimate_cost, pick_model, prompt_cache_cost
from copilot.llm import Reply

PRICES = {"cheap": (1.0, 5.0), "strong": (3.0, 15.0)}   # made-up prices, just for this check

print("one call:", estimate_cost(2000, 500, PRICES["cheap"]), "dollars")
print("same call on strong:", estimate_cost(2000, 500, PRICES["strong"]), "dollars")
print("route extract ->", pick_model("extract"), "| route unknown ->", pick_model("whatever"))

calls = []


def fake_ask(user, system="", model="m"):
    calls.append(user)
    return Reply(text=f"answer to {user}", input_tokens=2000, output_tokens=500)


ask = CachedAsk(fake_ask)
spend = Spend()
for question in ["fit?", "fit?", "stories?", "fit?"]:
    spend.add("cheap", ask(question), PRICES)
print("model really called:", len(calls), "times | hits:", ask.hits, "misses:", ask.misses)
print("tokens paid for:", spend.input_tokens, "in,", spend.output_tokens, "out | dollars:", round(spend.dollars, 4))

without, with_cache = prompt_cache_cost(prefix_tokens=3000, calls=20, input_price=1.0)
print(f"prefix of 3000 tokens, 20 calls: {without:.4f} -> {with_cache:.4f} dollars")