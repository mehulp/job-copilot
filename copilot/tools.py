from pathlib import Path

from copilot.cvdata import cv_evidence, cv_to_text
from copilot.evals import safe_path
from copilot.keywords import extract_keywords
from copilot.scoring import fit_score
from copilot.storage import load_json
from copilot.textio import load_text
from copilot.vectorstore import retrieve

CV_PATH = "data/cv.json"
INDEX_PATH = "data/story_index.json"
DATA_ROOT = "data"


def data_file(path: str) -> str:
    """Resolve a path from the model, and refuse anything outside the data folder."""
    # Callers give paths like "data/jd.txt", relative to the project folder, so resolve first.
    return str(safe_path(str(Path(path).resolve()), DATA_ROOT))


def score_fit_tool(jd_path: str) -> dict:
    """Keyword fit between the CV and a job description."""
    # TODO 10: read the job description and the CV, find the keywords of each, and call fit_score.
    #   Return a dictionary with "fit_percent" (the score) and "missing_keywords"
    #   (the missing words, in alphabetical order, at most 40).
    #   Hint 1: you wrote exactly this in cmd_score. sorted(missing)[:40] gives the first 40.
    #   Sample input:  score_fit_tool("data/sample/jd.txt")   (with the sample CV)
    #   Sample output: {"fit_percent": 14, "missing_keywords": ["accountable", "apis", "applications", ...]}
    #     (40 words in all)
    jd_text = load_text(data_file(jd_path))
    cv_text = cv_to_text(load_json(CV_PATH))
    jd_keywords = extract_keywords(jd_text)
    cv_keywords = extract_keywords(cv_text)
    fit_percent, _matched, missing_keywords = fit_score(jd_keywords, cv_keywords)
    return {"fit_percent": fit_percent, "missing_keywords": sorted(missing_keywords)[:40]}


def best_stories_tool(jd_path: str, top: int = 3) -> list[dict]:
    """The stories that are closest in meaning to a job description."""
    # TODO 11: load the story index, retrieve with the whole job description as the query, and
    #   return a list of small dictionaries, each with the story's id, its title, and its
    #   score rounded to 2 decimals.
    #   Hint 1: you wrote retrieve in step 11. round(hit.score, 2) rounds a number.
    #   Sample input:  best_stories_tool("data/jd.txt", top=2)
    #   Sample output: [{"id": "druva-release-turnaround", "title": "Making release handovers predictable at Druva", "score": 0.71},
    #                   {"id": "druva-config-driven-onboarding", "title": "Making workload onboarding configuration-driven", "score": 0.66}]
    #     (your scores will differ)
    index = load_json(INDEX_PATH)
    jd_text = load_text(data_file(jd_path))
    hits = retrieve(jd_text, index, k=top)
    return [{"id": hit.id, "title": hit.title, "score": round(hit.score, 2)} for hit in hits]



def list_cv_bullets_tool() -> list[str]:
    """Every bullet in the CV's experience."""
    return cv_evidence(load_json(CV_PATH))


REGISTRY = {
    "score_fit": score_fit_tool,
    "best_stories": best_stories_tool,
    "list_cv_bullets": list_cv_bullets_tool,
}

TOOLS = [
    {
        "name": "score_fit",
        "description": "Score how well the CV matches a job description by keywords. Returns the fit percentage and the keywords from the job description that the CV does not contain. A crude measure: use it as a hint.",
        "input_schema": {
            "type": "object",
            "properties": {"jd_path": {"type": "string", "description": "Path to the job description text file"}},
            "required": ["jd_path"],
        },
    },
    # TODO 12: add the descriptions of best_stories and list_cv_bullets, in the same shape.
    #   Hint 1: "name" must match the key in REGISTRY. "input_schema" lists the arguments in
    #   "properties", and the ones that must be present in "required". A tool with no arguments
    #   has "properties": {}.
    #   Sample (list_cv_bullets, which has no arguments):
    #     {"name": "list_cv_bullets", "description": "List every experience bullet in the CV.",
    #      "input_schema": {"type": "object", "properties": {}}}
    {
        "name": "best_stories",
        "description": "Find the stories that are closest in meaning to a job description. Returns a list of stories with their id, title, and score.",
        "input_schema": {
            "type": "object",
            "properties": {
                "jd_path": {"type": "string", "description": "Path to the job description text file"},
                "top": {"type": "integer", "description": "Number of top stories to return", "default": 3},
            },
            "required": ["jd_path"],
        },
    },
    {
        "name": "list_cv_bullets",
        "description": "List every experience bullet in the CV.",
        "input_schema": {"type": "object", "properties": {}},
    },
]