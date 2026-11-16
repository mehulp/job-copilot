from copilot.extract import ExtractionError, parse_json_reply, validate_requirements

GOOD = (
    '{"title": "Engineering Manager", "seniority": "manager", "location": "Pune", '
    '"must_have": ["AWS"], "nice_to_have": [], "responsibilities": ["Lead a team"]}'
)
FENCED = "```json\n" + GOOD + "\n```"
CHATTY = "Sure! Here is the JSON you asked for: " + GOOD
MISSING_KEY = '{"title": "Engineering Manager"}'
WRONG_TYPE = GOOD.replace('["AWS"]', '"AWS"')

cases = [
    ("good", GOOD),
    ("fenced", FENCED),
    ("chatty", CHATTY),
    ("missing key", MISSING_KEY),
    ("wrong type", WRONG_TYPE),
]
for name, reply in cases:
    try:
        data = validate_requirements(parse_json_reply(reply))
        print(f"{name}: OK ({data['title']})")
    except ExtractionError as err:
        print(f"{name}: rejected: {err}")