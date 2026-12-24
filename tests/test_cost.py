"""Cost estimates, routing, the answer cache and prompt-cache savings (was check16.py)."""
import pytest

from copilot.cost import PRICES, ROUTES, CachedAsk, Spend, cache_key, estimate_cost, pick_model, prompt_cache_cost
from copilot.llm import MODEL, Reply

MADE_UP = {"cheap": (1.0, 5.0), "strong": (3.0, 15.0)}


def test_estimate_cost_uses_separate_input_and_output_prices():
    assert estimate_cost(2000, 500, MADE_UP["cheap"]) == pytest.approx(0.0045)
    assert estimate_cost(2000, 500, MADE_UP["strong"]) == pytest.approx(0.0135)
    assert estimate_cost(0, 0, MADE_UP["cheap"]) == 0.0


def test_real_prices_are_filled_in():
    assert set(PRICES) >= set(ROUTES.values())
    for model, (price_in, price_out) in PRICES.items():
        assert price_in > 0 and price_out > price_in, model


def test_pick_model_routes_known_tasks_and_defaults_to_the_cheap_model():
    assert pick_model("agent") == ROUTES["agent"]
    assert pick_model("something else") == MODEL
    assert pick_model("x", {"x": "m1"}) == "m1"


def test_cache_key_is_stable_and_sensitive_to_every_part():
    base = cache_key("m", "sys", "question")
    assert base == cache_key("m", "sys", "question")
    assert len({base, cache_key("m2", "sys", "question"), cache_key("m", "sys2", "question"),
                cache_key("m", "sys", "question2")}) == 4


def make_counting_ask():
    calls = []

    def fake_ask(user, system="", model="m"):
        calls.append(user)
        return Reply(text=f"answer to {user}", input_tokens=2000, output_tokens=500)

    fake_ask.calls = calls
    return fake_ask


def test_cached_ask_answers_repeats_for_free():
    fake_ask = make_counting_ask()
    ask = CachedAsk(fake_ask)
    spend = Spend()
    for question in ["fit?", "fit?", "stories?", "fit?"]:
        spend.add("cheap", ask(question), MADE_UP)
    assert len(fake_ask.calls) == 2
    assert (ask.hits, ask.misses) == (2, 2)
    assert (spend.input_tokens, spend.output_tokens) == (4000, 1000)  # only the two real calls cost tokens
    assert spend.dollars == pytest.approx(0.009)


def test_cached_hit_returns_the_stored_text_with_zero_tokens():
    ask = CachedAsk(make_counting_ask())
    first = ask("fit?")
    again = ask("fit?")
    assert again.text == first.text == "answer to fit?"
    assert (again.input_tokens, again.output_tokens) == (0, 0)


def test_cached_ask_separates_different_models_and_system_prompts():
    fake_ask = make_counting_ask()
    ask = CachedAsk(fake_ask)
    ask("q", system="a", model="m1")
    ask("q", system="b", model="m1")
    ask("q", system="a", model="m2")
    assert len(fake_ask.calls) == 3


def test_cached_ask_survives_a_restart(tmp_path):
    path = str(tmp_path / "cache.json")
    CachedAsk(make_counting_ask(), path)("fit?")

    def must_not_be_called(user, system="", model="m"):
        raise AssertionError("the answer should have come from disk")

    reopened = CachedAsk(must_not_be_called, path)
    assert reopened("fit?").text == "answer to fit?"
    assert (reopened.hits, reopened.misses) == (1, 0)


def test_prompt_cache_saves_money_on_a_repeated_prefix():
    without, with_cache = prompt_cache_cost(prefix_tokens=3000, calls=20, input_price=1.0)
    assert without == pytest.approx(0.06)
    assert with_cache == pytest.approx(3000 * (1.25 + 0.1 * 19) / 1_000_000)
    assert with_cache < without
    # A single call never benefits: it only pays the write premium.
    one_without, one_with = prompt_cache_cost(prefix_tokens=3000, calls=1, input_price=1.0)
    assert one_with > one_without
