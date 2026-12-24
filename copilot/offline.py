"""Pieces that let the demo run with no API key and no model download."""
import hashlib
import json
from types import SimpleNamespace

from copilot.cost import CachedAsk
from copilot.keywords import extract_keywords
from copilot.llm import MODEL, Reply

NOT_RECORDED = "(no recorded answer for this prompt: run with --live)"

STANDIN_DIMS = 4096
STANDIN_LABEL = "stand-in embedder (hashed character n-grams: lexical, not semantic)"


def _slot(piece: str) -> int:
    """A stable position for a piece of text. (Python's own hash() changes on every run.)"""
    return int.from_bytes(hashlib.sha256(piece.encode()).digest()[:4], "big") % STANDIN_DIMS


def standin_embed(texts: list[str]) -> list[list[float]]:
    """A deterministic stand-in for the real embedding model: count three-letter pieces of each word.

    It needs no download and gives the same numbers on every run. It only sees spelling, so
    "engineer" and "engineering" look alike but "manage" and "lead" do not.
    """
    vectors = []
    for text in texts:
        vector = [0.0] * STANDIN_DIMS
        for word in extract_keywords(text):
            padded = f"#{word}#"
            for start in range(len(padded) - 2):
                vector[_slot(padded[start:start + 3])] += 1.0
        vectors.append(vector)
    return vectors


def estimate_tokens(text: str) -> int:
    """A rough token count: about four characters per token. An estimate, never a measurement."""
    return max(1, round(len(text) / 4))


class OfflineAsk:
    """Answer model calls from recorded answers, through the existing CachedAsk layer."""

    def __init__(self, answers: dict[str, str]):
        self.cache = CachedAsk(self._not_recorded)
        self.cache.store.update(answers)

    @staticmethod
    def _not_recorded(user: str, system: str = "", model: str = MODEL) -> Reply:
        return Reply(text=NOT_RECORDED, input_tokens=0, output_tokens=0)

    def __call__(self, user: str, system: str = "", max_tokens: int = 0, model: str = MODEL) -> Reply:
        return self.cache(user, system=system, model=model)

    @property
    def hits(self) -> int:
        return self.cache.hits

    @property
    def misses(self) -> int:
        return self.cache.misses


class Metered:
    """Wrap an ask function and note the tokens of every call: real ones, or estimates for replays."""

    def __init__(self, ask_fn, estimate: bool):
        self.ask_fn = ask_fn
        self.estimate = estimate
        self.calls: list[tuple[str, int, int]] = []

    def __call__(self, user: str, system: str = "", max_tokens: int = 0, model: str = MODEL) -> Reply:
        reply = self.ask_fn(user, system=system, max_tokens=max_tokens, model=model)
        if self.estimate:
            self.calls.append((model, estimate_tokens(system + user), estimate_tokens(reply.text)))
        else:
            self.calls.append((model, reply.input_tokens, reply.output_tokens))
        return reply


class ScriptedAgent:
    """Stand in for the model in the agent loop: ask for the three tools, then write a fixed answer.

    The tools themselves run for real. Only the model's turns are scripted. Written to the same
    shape as the real API reply, so run_agent cannot tell the difference.
    """

    CALLS = (
        ("demo_fit", "score_fit", lambda jd: {"jd_path": jd}),
        ("demo_stories", "best_stories", lambda jd: {"jd_path": jd, "top": 3}),
        ("demo_bullets", "list_cv_bullets", lambda jd: {}),
    )

    def __init__(self, jd_path: str, final_template: str):
        self.jd_path = jd_path
        self.final_template = final_template
        self.tool_results: dict[str, object] = {}

    def __call__(self, messages, system="", tools=None, max_tokens=0):
        size = estimate_tokens(system + json.dumps(tools or []) + json.dumps(messages, default=str))
        if len(messages) == 1:
            blocks = [
                SimpleNamespace(type="tool_use", id=call_id, name=name, input=make_input(self.jd_path))
                for call_id, name, make_input in self.CALLS
            ]
            return self._reply("tool_use", blocks, size, 60)
        for result in messages[-1]["content"]:
            self.tool_results[result["tool_use_id"]] = json.loads(result["content"])
        text = self._final_text()
        return self._reply("end_turn", [SimpleNamespace(type="text", text=text)], size, estimate_tokens(text))

    @staticmethod
    def _reply(stop_reason, blocks, tokens_in, tokens_out):
        usage = SimpleNamespace(input_tokens=tokens_in, output_tokens=tokens_out)
        return SimpleNamespace(stop_reason=stop_reason, content=blocks, usage=usage)

    def _final_text(self) -> str:
        fit = self.tool_results.get("demo_fit", {})
        stories = self.tool_results.get("demo_stories", [])
        if isinstance(fit, dict) and "error" in fit:
            fit = {}
        missing = ", ".join((fit.get("missing_keywords") or [])[:6]) or "none found"
        story_lines = "\n".join(f"- {story['title']}" for story in stories if isinstance(story, dict)) or "- none found"
        return self.final_template.format(
            fit_percent=fit.get("fit_percent", "unknown"), missing=missing, story_lines=story_lines
        )


def load_recording(path: str) -> dict:
    """Read a recording: {"_note": ..., "answers": {cache key: text}, "agent_final": template}."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
