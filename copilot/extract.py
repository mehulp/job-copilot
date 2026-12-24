import json
import re

from copilot.llm import ask

SYSTEM = (
    "You read job descriptions and return facts as JSON. "
    "Reply with JSON only: no explanation and no code fences."
)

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
    cleaned = re.sub(r"```(json)?\n(.*?)\n```", r"\2", text, flags=re.DOTALL)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as err:
        raise ExtractionError(f"Reply is not valid JSON (line {err.lineno}, column {err.colno}): {err.msg}") from err
    if not isinstance(data, dict):
        raise ExtractionError("Reply is not a valid JSON object")
    return data


def validate_requirements(data: dict) -> dict:
    """Check that the reply has every key, with the right kind of value."""
    missing_keys = [key for key in TEXT_KEYS + LIST_KEYS if key not in data]
    if missing_keys:
        raise ExtractionError(f"Reply is missing keys: {', '.join(missing_keys)}")
    for key in TEXT_KEYS:
        if not isinstance(data[key], str):
            raise ExtractionError(f"Key '{key}' should be a string, but got {type(data[key]).__name__}")

    for key in LIST_KEYS:
        if not isinstance(data[key], list):
            raise ExtractionError(f"Key '{key}' should be a list, but got {type(data[key]).__name__}")
        if not all(isinstance(item, str) for item in data[key]):
            raise ExtractionError(f"All items in key '{key}' should be strings")
    return data


def extract_requirements(jd_text: str, retries: int = 1, ask_fn=ask) -> dict:
    """Ask the model for the job's requirements, retrying if the reply is unusable."""
    prompt = PROMPT.replace("<<JD>>", jd_text)
    last_error = None
    for _ in range(retries + 1):
        reply = ask_fn(prompt, system=SYSTEM, max_tokens=4000)
        try:
            return validate_requirements(parse_json_reply(reply.text))
        except ExtractionError as err:
            last_error = err
    raise ExtractionError(
        f"Could not extract requirements after {retries + 1} attempts: {last_error}"
    )