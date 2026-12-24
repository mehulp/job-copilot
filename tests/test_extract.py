"""Turning model replies into checked requirements (was try_extract.py)."""
import json

import pytest

from copilot.extract import ExtractionError, extract_requirements, parse_json_reply, validate_requirements
from copilot.llm import Reply

GOOD = json.dumps(
    {
        "title": "Engineering Manager",
        "seniority": "manager",
        "location": "Pune",
        "must_have": ["AWS"],
        "nice_to_have": [],
        "responsibilities": ["Lead a team"],
    }
)


def parse_and_validate(text):
    return validate_requirements(parse_json_reply(text))


def test_good_reply_is_accepted():
    assert parse_and_validate(GOOD)["title"] == "Engineering Manager"


def test_code_fences_are_stripped():
    assert parse_and_validate("```json\n" + GOOD + "\n```")["location"] == "Pune"


def test_chatty_reply_is_rejected():
    with pytest.raises(ExtractionError, match="not valid JSON"):
        parse_json_reply("Sure! Here is the JSON you asked for: " + GOOD)


def test_json_that_is_not_an_object_is_rejected():
    with pytest.raises(ExtractionError, match="not a valid JSON object"):
        parse_json_reply("[1, 2]")


def test_missing_keys_are_named():
    with pytest.raises(ExtractionError, match="seniority, location, must_have"):
        parse_and_validate('{"title": "Engineering Manager"}')


def test_wrong_types_are_named():
    with pytest.raises(ExtractionError, match="'must_have' should be a list"):
        parse_and_validate(GOOD.replace('["AWS"]', '"AWS"'))
    with pytest.raises(ExtractionError, match="'title' should be a string"):
        parse_and_validate(GOOD.replace('"Engineering Manager"', "5"))
    with pytest.raises(ExtractionError, match="items in key 'must_have'"):
        parse_and_validate(GOOD.replace('["AWS"]', "[1]"))


def make_ask(replies):
    """A fake ask function that returns the given texts in order, and records its calls."""
    calls = []

    def ask_fn(prompt, system="", max_tokens=0):
        calls.append({"prompt": prompt, "system": system, "max_tokens": max_tokens})
        return Reply(text=replies[len(calls) - 1], input_tokens=1, output_tokens=1)

    ask_fn.calls = calls
    return ask_fn


def test_extract_requirements_puts_the_jd_in_the_prompt():
    ask_fn = make_ask([GOOD])
    data = extract_requirements("We need a leader of ten engineers.", ask_fn=ask_fn)
    assert data["must_have"] == ["AWS"]
    assert "We need a leader of ten engineers." in ask_fn.calls[0]["prompt"]
    assert "<<JD>>" not in ask_fn.calls[0]["prompt"]


def test_extract_requirements_retries_once_then_succeeds():
    ask_fn = make_ask(["not json", GOOD])
    assert extract_requirements("jd", ask_fn=ask_fn)["title"] == "Engineering Manager"
    assert len(ask_fn.calls) == 2


def test_extract_requirements_gives_up_after_the_retries():
    ask_fn = make_ask(["not json", "still not json"])
    with pytest.raises(ExtractionError, match="after 2 attempts"):
        extract_requirements("jd", ask_fn=ask_fn)
    assert len(ask_fn.calls) == 2
