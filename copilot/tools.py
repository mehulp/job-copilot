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
    jd_text = load_text(data_file(jd_path))
    cv_text = cv_to_text(load_json(CV_PATH))
    jd_keywords = extract_keywords(jd_text)
    cv_keywords = extract_keywords(cv_text)
    fit_percent, _matched, missing_keywords = fit_score(jd_keywords, cv_keywords)
    return {"fit_percent": fit_percent, "missing_keywords": sorted(missing_keywords)[:40]}


def best_stories_tool(jd_path: str, top: int = 3) -> list[dict]:
    """The stories that are closest in meaning to a job description."""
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