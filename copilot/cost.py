"""Know what each call costs, send each task to the right model, and never pay twice."""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from copilot.llm import MODEL, Reply

# Dollars per million tokens: (input, output). From the pricing page, checked 2026-11-17.
# Haiku 5.5 is the price for prompts up to 100,000 tokens. Longer prompts pay 0.50 / 2.50.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}

# Which model for which kind of task. Cheap by default.
ROUTES = {
    "extract": "claude-haiku-5-5",
    "summarise": "claude-haiku-5-5",
    "agent": "claude-sonnet-5-5",
}


def estimate_cost(input_tokens: int, output_tokens: int, price: tuple[float, float]) -> float:
    # TODO 1: dollars for one call. price is (input, output) dollars per million tokens.
    #         Hint 1: multiply each token count by its own price, add, divide by 1_000_000.
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


def pick_model(task: str, routes: dict[str, str] = ROUTES) -> str:
    # TODO 2: the model for this task; a task that is not in routes gets the cheap default, MODEL.
    #         Hint 1: a dictionary has .get(key, default).
    return routes.get(task, MODEL)


def cache_key(model: str, system: str, user: str) -> str:
    # TODO 3: one string that is the same for the same (model, system, user) and different otherwise.
    #         Hint 1: json.dumps a list of the three, then hash the bytes with hashlib.sha256.
    #         Hint 2: hashlib.sha256(...).hexdigest() gives a hex string.
    key_string = json.dumps([model, system, user])
    return hashlib.sha256(key_string.encode()).hexdigest()


class CachedAsk:
    """Wrap any ask function so an identical question is answered from disk, for free."""

    def __init__(self, ask_fn, path: str | None = None):
        self.ask_fn = ask_fn
        self.path = Path(path) if path else None
        self.hits = 0
        self.misses = 0
        self.store: dict[str, str] = {}
        if self.path and self.path.exists():
            self.store = json.loads(self.path.read_text())

    def __call__(self, user: str, system: str = "", model: str = MODEL) -> Reply:
        # TODO 4: build the key. If it is in self.store: count a hit and return a Reply with the
        #         stored text and 0 input and 0 output tokens (it cost nothing). Otherwise count a
        #         miss, call self.ask_fn(user, system=system, model=model), store reply.text under
        #         the key, save the store to self.path if there is one, and return the reply.
        #         Hint 1: Reply(text=..., input_tokens=0, output_tokens=0) for the hit.
        key = cache_key(model, system, user)
        if key in self.store:
            self.hits += 1
            return Reply(text=self.store[key], input_tokens=0, output_tokens=0)
        else:
            self.misses += 1
            reply = self.ask_fn(user, system=system, model=model)
            self.store[key] = reply.text
            if self.path:
                self.path.write_text(json.dumps(self.store))
            return reply


@dataclass
class Spend:
    """Running total of tokens and dollars for a session."""
    input_tokens: int = 0
    output_tokens: int = 0
    dollars: float = 0.0

    def add(self, model: str, reply: Reply, prices: dict = PRICES) -> None:
        # TODO 5: add the reply's tokens to the totals, and its cost (use estimate_cost with
        #         prices[model]) to dollars.
        #         Hint 1: three += lines.
        self.input_tokens += reply.input_tokens
        self.output_tokens += reply.output_tokens
        self.dollars += estimate_cost(reply.input_tokens, reply.output_tokens, prices[model])


def prompt_cache_cost(prefix_tokens: int, calls: int, input_price: float,
                      write_mult: float = 1.25, read_mult: float = 0.1) -> tuple[float, float]:
    # TODO 6: dollars for a prefix sent `calls` times: (without caching, with caching).
    #         Without: every call pays for the whole prefix. With: one write at write_mult,
    #         then calls - 1 reads at read_mult.
    #         Hint 1: input_price is dollars per million tokens, so divide by 1_000_000 at the end.
    without_cache = (prefix_tokens * input_price * calls) / 1_000_000
    with_cache = (prefix_tokens * input_price * (write_mult + read_mult * (calls - 1))) / 1_000_000
    return without_cache, with_cache