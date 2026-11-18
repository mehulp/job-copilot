import json
import re

from copilot.llm import ask

SYSTEM = (
    "You read job descriptions and return facts as JSON. "
    "Reply with JSON only: no explanation and no code fences."
)

# TODO 1: write PROMPT, a triple-quoted string that asks for a JSON object with these keys:
#   title (text), seniority (one of: manager, senior manager, director, other),
#   location (text), must_have, nice_to_have, responsibilities (each a list of text).
#   Tell the model to use only what the job description says, and to use empty text
#   or an empty list when something is not stated.
#   End it with the line <<JD>>, where the job description will be put.
#   Hint 1: show the model the exact shape, as an example object with a sample value for each key.
PROMPT = '''
You are a helpful assistant that extracts information from job descriptions.

Please extract the following information from the job description below and return it as a JSON object:

{
  "title": "Software Engineer",
  "seniority": "senior manager",
  "location": "New York, NY",
  "must_have": ["Python", "Django"],
  "nice_to_have": ["JavaScript", "React"],
  "responsibilities": ["Develop and maintain web applications", "Collaborate with team members"]
}

If any information is not stated in the job description, use an empty string or an empty list for that field.

<<JD>>
'''

TEXT_KEYS = ("title", "seniority", "location")
LIST_KEYS = ("must_have", "nice_to_have", "responsibilities")


class ExtractionError(Exception):
    """Raised when the model's reply cannot be turned into valid requirements."""


def parse_json_reply(text: str) -> dict:
    """Parse a reply as a JSON object, even if it is wrapped in code fences."""
    # TODO 2: remove code fences around the reply, if there are any, using re.sub
    #   Hint 1: a fence is three backticks at the start (maybe followed by the word json),
    #   and three backticks at the end.
    cleaned = re.sub(r"```(json)?\n(.*?)\n```", r"\2", text, flags=re.DOTALL)
    # TODO 3: parse the cleaned text with json.loads; if that fails, raise ExtractionError
    #   with a clear message, keeping the original error attached
    #   Hint 1: you did the same with json.JSONDecodeError in storage.py.
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as err:
        raise ExtractionError(f"Reply is not valid JSON (line {err.lineno}, column {err.colno}): {err.msg}") from err
    # TODO 4: if the result is not a dict, raise ExtractionError; otherwise return it
    #   Hint 1: isinstance(data, dict) tells you the type.
    if not isinstance(data, dict):
        raise ExtractionError("Reply is not a valid JSON object")
    return data


def validate_requirements(data: dict) -> dict:
    """Check that the reply has every key, with the right kind of value."""
    # TODO 5: find the keys that are missing; if there are any, raise ExtractionError naming them
    #   Hint 1: a list comprehension over TEXT_KEYS + LIST_KEYS, keeping the keys not in data.
    missing_keys = [key for key in TEXT_KEYS + LIST_KEYS if key not in data]
    if missing_keys:
        raise ExtractionError(f"Reply is missing keys: {', '.join(missing_keys)}")
    # TODO 6: check that each text key holds a str; raise ExtractionError naming the key if not
    #   Hint 1: isinstance(data[key], str)
    for key in TEXT_KEYS:
        if not isinstance(data[key], str):
            raise ExtractionError(f"Key '{key}' should be a string, but got {type(data[key]).__name__}")

    # TODO 7: check that each list key holds a list whose items are all str
    #   Hint 1: all(... for item in value) checks every item.
    for key in LIST_KEYS:
        if not isinstance(data[key], list):
            raise ExtractionError(f"Key '{key}' should be a list, but got {type(data[key]).__name__}")
        if not all(isinstance(item, str) for item in data[key]):
            raise ExtractionError(f"All items in key '{key}' should be strings")
    # TODO 8: return data
    return data


def extract_requirements(jd_text: str, retries: int = 1, ask_fn=ask) -> dict:
    """Ask the model for the job's requirements, retrying if the reply is unusable."""
    # TODO 9: put jd_text into PROMPT in place of <<JD>>
    #   Hint 1: you did the same in summarise.py.
    prompt = PROMPT.replace("<<JD>>", jd_text)
    last_error = None
    # TODO 10: try up to retries + 1 times: call ask(), parse the reply, validate it,
    #   and return the result as soon as one attempt works
    #   Hint 1: a for loop over range(retries + 1), with try and except ExtractionError inside.
    for _ in range(retries + 1):
        reply = ask_fn(prompt, system=SYSTEM, max_tokens=4000)
        try:
            return validate_requirements(parse_json_reply(reply.text))
        except ExtractionError as err:
            last_error = err
    # TODO 11: remember the last error, and after all the attempts fail, raise ExtractionError
    #   that includes it
    #   Hint 1: set a variable before the loop, and update it inside the except block.
    raise ExtractionError(
        f"Could not extract requirements after {retries + 1} attempts: {last_error}"
    )