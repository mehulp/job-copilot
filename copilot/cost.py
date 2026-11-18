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
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


def pick_model(task: str, routes: dict[str, str] = ROUTES) -> str:
    return routes.get(task, MODEL)


def cache_key(model: str, system: str, user: str) -> str:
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
        self.input_tokens += reply.input_tokens
        self.output_tokens += reply.output_tokens
        self.dollars += estimate_cost(reply.input_tokens, reply.output_tokens, prices[model])


def prompt_cache_cost(prefix_tokens: int, calls: int, input_price: float,
                      write_mult: float = 1.25, read_mult: float = 0.1) -> tuple[float, float]:
    without_cache = (prefix_tokens * input_price * calls) / 1_000_000
    with_cache = (prefix_tokens * input_price * (write_mult + read_mult * (calls - 1))) / 1_000_000
    return without_cache, with_cache