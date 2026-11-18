import argparse
import sys
import json
from contextlib import closing
from typing import Optional

from copilot import db
from copilot.cvdata import cv_to_text, cv_evidence
from copilot.keywords import extract_keywords
from copilot.models import STATUSES, Application, Job
from copilot.scoring import fit_score, format_report
from copilot.storage import DataFileError, load_json, save_json
from copilot.textio import load_text
from copilot.llm import LLMError
from copilot.summarise import summarise_jd
from copilot.extract import extract_requirements, ExtractionError
from copilot.embeddings import best_matches, coverage

from copilot.rag import suggest
from copilot.vectorstore import build_index, retrieve
from copilot.compare import compare_models, format_results
from copilot.summarise import PROMPT as SUMMARY_PROMPT
from copilot.summarise import SYSTEM as SUMMARY_SYSTEM

from copilot.agent import AgentError, run_agent
from copilot.demo import make_backend, run_demo, run_guardrails
from copilot.evals import run_fit_eval
from copilot.metrics import collect, format_metrics
from copilot.tools import REGISTRY, TOOLS

DB_PATH = "data/copilot.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="copilot",
        description="Job Search Copilot: match your CV to job descriptions.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    score = subparsers.add_parser(
        "score", help="score your CV against a job description"
    )
    score.add_argument(
        "--jd", required=True, help="path to the job description (text file)"
    )
    score.add_argument(
        "--cv", default="data/cv.json", help="path to your CV (JSON file)"
    )
    score.add_argument(
        "--top", type=int, default=40, help="words to show per list"
    )

    stories = subparsers.add_parser("stories", help="list your stories")
    stories.add_argument(
        "--file", default="data/stories.json", help="path to your stories (JSON file)"
    )
    stories.add_argument("--theme", help="only show stories with this theme")

    add = subparsers.add_parser("add", help="record a new application")
    add.add_argument("--company", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--location", default="")
    add.add_argument("--url", default="")
    add.add_argument("--jd", help="path to the job description (text file)")

    listing = subparsers.add_parser("list", help="list your applications")
    listing.add_argument("--status", choices=STATUSES, help="only show this status")

    status = subparsers.add_parser("status", help="change an application's status")
    status.add_argument("id", type=int, help="application number")
    status.add_argument("new_status", choices=STATUSES)

    summarise = subparsers.add_parser(
        "summarise", help="summarise a job description with the model"
    )
    summarise.add_argument(
        "--jd", required=True, help="path to the job description (text file)"
    )

    extract = subparsers.add_parser(
        "extract", help="extract a job's requirements as JSON"
    )
    extract.add_argument(
        "--jd", required=True, help="path to the job description (text file)"
    )
    extract.add_argument("--out", help="save the result to this JSON file")

    semantic = subparsers.add_parser(
        "semantic", help="match requirements to CV bullets by meaning"
    )
    semantic.add_argument(
        "--requirements", required=True, help="path to a requirements file (JSON)"
    )
    semantic.add_argument(
        "--cv", default="data/cv.json", help="path to your CV (JSON file)"
    )
    semantic.add_argument(
        "--threshold", type=float, default=0.6, help="similarity that counts as a match"
    )

    index = subparsers.add_parser("index", help="build a search index of your stories")
    index.add_argument(
        "--stories", default="data/stories.json", help="path to your stories (JSON file)"
    )
    index.add_argument(
        "--out", default="data/story_index.json", help="where to save the index"
    )

    match = subparsers.add_parser(
        "match-stories", help="find your best stories for a job"
    )
    match.add_argument(
        "--requirements", required=True, help="path to a requirements file (JSON)"
    )
    match.add_argument(
        "--index", default="data/story_index.json", help="path to the story index"
    )
    match.add_argument("--top", type=int, default=3, help="how many stories to show")
    match.add_argument(
        "--explain", action="store_true", help="ask the model how to use each story"
    )

    compare = subparsers.add_parser("compare", help="run one task on several models")
    compare.add_argument(
        "--jd", required=True, help="path to the job description (text file)"
    )
    compare.add_argument(
        "--models",
        nargs="+",
        default=["claude-haiku-5-5", "claude-sonnet-5-5"],
        help="the models to compare",
    )

    agent = subparsers.add_parser(
        "agent", help="let the model use tools to prepare an application"
    )
    agent.add_argument(
        "--jd", required=True, help="path to the job description (text file)"
    )
    agent.add_argument(
        "--max-steps", type=int, default=6, help="the most steps the agent may take"
    )

    evaluate = subparsers.add_parser(
        "eval", help="check the fit scorer against hand-labelled job descriptions"
    )
    evaluate.add_argument(
        "--golden",
        default="data/sample/golden_fit.json",
        help="path to the golden cases (JSON file)",
    )

    demo = subparsers.add_parser(
        "demo", help="run the whole copilot on sample data (offline by default)"
    )
    demo.add_argument("--jd", default="data/sample/jd.txt", help="job description (text file)")
    demo.add_argument("--cv", default="data/sample/cv.json", help="CV (JSON file)")
    demo.add_argument("--stories", default="data/sample/demo_stories.json", help="stories (JSON file)")
    demo.add_argument(
        "--recording", default="data/sample/demo_recording.json", help="recorded sample answers (JSON file)"
    )
    mode = demo.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="replay recorded answers (the default)")
    mode.add_argument("--live", action="store_true", help="call the real model (needs ANTHROPIC_API_KEY)")
    demo.add_argument(
        "--embeddings",
        choices=("standin", "local"),
        help="standin: no download (offline default). local: the real embedding model (live default)",
    )
    demo.add_argument("--threshold", type=float, help="similarity that counts as covered")
    demo.add_argument("--max-steps", type=int, default=6, help="most agent turns")
    demo.add_argument(
        "--guardrails", action="store_true", help="show the guardrails working instead of the demo"
    )

    metrics = subparsers.add_parser(
        "metrics", help="golden-set pass rate, cost and latency of one offline demo run"
    )
    metrics.add_argument("--golden", default="data/sample/golden_fit.json", help="golden cases (JSON file)")
    metrics.add_argument("--jd", default="data/sample/jd.txt", help="job description (text file)")
    metrics.add_argument("--cv", default="data/sample/cv.json", help="CV (JSON file)")
    metrics.add_argument("--stories", default="data/sample/demo_stories.json", help="stories (JSON file)")
    metrics.add_argument(
        "--recording", default="data/sample/demo_recording.json", help="recorded sample answers (JSON file)"
    )

    return parser


def cmd_score(args: argparse.Namespace) -> int:
    jd = extract_keywords(load_text(args.jd))
    cv = extract_keywords(cv_to_text(load_json(args.cv)))
    score, matched, missing = fit_score(jd, cv)
    print(format_report(score, matched, missing, max_items=args.top))
    return 0


def cmd_stories(args: argparse.Namespace) -> int:
    for story in load_json(args.file):
        if args.theme and args.theme not in story["themes"]:
            continue
        print(f"{story['id']}: {story['title']}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    description = load_text(args.jd) if args.jd else ""
    job = Job(
        company=args.company,
        title=args.title,
        location=args.location,
        url=args.url,
        description=description,
    )
    with closing(db.connect(DB_PATH)) as conn:
        app_id = db.add_application(conn, Application(job=job))
    print(f"Saved application {app_id}: {job.company}, {job.title}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    with closing(db.connect(DB_PATH)) as conn:
        apps = db.list_applications(conn, status=args.status)
    if not apps:
        print("No applications yet.")
        return 0
    for app in apps:
        print(f"{app.id:>3}  {app.status:<13}  {app.job.company:<22}  {app.job.title}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    with closing(db.connect(DB_PATH)) as conn:
        db.update_status(conn, args.id, args.new_status)
    print(f"Application {args.id} is now '{args.new_status}'.")
    return 0


def cmd_summarise(args: argparse.Namespace) -> int:
    reply = summarise_jd(load_text(args.jd))
    print(reply.text)
    print(f"\n(tokens: {reply.input_tokens} in, {reply.output_tokens} out)")
    return 0

def cmd_extract(args: argparse.Namespace) -> int:
    data = extract_requirements(load_text(args.jd))
    if args.out:
        save_json(data, args.out)
        print(f"Saved the requirements to {args.out}")
    else:
        print(json.dumps(data, indent=2))
    return 0

def cmd_semantic(args: argparse.Namespace) -> int:
    requirements = load_json(args.requirements)["must_have"]
    evidence = cv_evidence(load_json(args.cv))
    matches = best_matches(requirements, evidence)
    for match in matches:
        print(f"{match.score:.2f}  {match.requirement}")
        print(f"      best match: {match.evidence}")
    share = coverage(matches, threshold=args.threshold)
    print(f"\nCovered at {args.threshold}: {share:.0%} of the must-haves")
    return 0

# 9. a new function, above main
def cmd_index(args: argparse.Namespace) -> int:
    index = build_index(load_json(args.stories))
    save_json(index, args.out)
    print(f"Indexed {len(index)} stories into {args.out}")
    return 0

# 10. a new function, above main
def cmd_match_stories(args: argparse.Namespace) -> int:
    requirements = load_json(args.requirements)["must_have"]
    index = load_json(args.index)
    hits = retrieve("\n".join(requirements), index, k=args.top)
    for hit in hits:
        print(f"{hit.score:.2f}  {hit.title}  [{hit.id}]")
    if args.explain:
        reply = suggest(requirements, hits)
        print("\n" + reply.text)
        print(f"\n(tokens: {reply.input_tokens} in, {reply.output_tokens} out)")
    return 0

def cmd_compare(args: argparse.Namespace) -> int:
    prompt = SUMMARY_PROMPT.replace("<<JD>>", load_text(args.jd))
    results = compare_models(prompt, args.models, system=SUMMARY_SYSTEM, max_tokens=1500)
    print(format_results(results))
    return 0

def cmd_agent(args: argparse.Namespace) -> int:
    goal = (
        f"Prepare me for the job described in {args.jd}. Check how well my CV fits, "
        "find my best stories, and list my CV bullets. Then give me: (1) the fit and "
        "the biggest gaps, (2) the three stories to prepare, (3) up to three CV bullets "
        "reworded for this job, using only facts that are already in the bullets, and "
        "(4) a four-line outreach message to a recruiter."
    )
    result = run_agent(goal, REGISTRY, TOOLS, max_steps=args.max_steps)
    print(result.text)
    print(f"\n({result.steps} steps, tokens: {result.input_tokens} in, {result.output_tokens} out)")
    return 0

def keyword_scorer(jd: str, cv: str) -> float:
    """The real fit scorer: the percent of JD keywords that also appear in the CV."""
    score, _matched, _missing = fit_score(extract_keywords(jd), extract_keywords(cv))
    return score


def cmd_eval(args: argparse.Namespace) -> int:
    data = load_json(args.golden)
    report = run_fit_eval(data["cv"], data["cases"], keyword_scorer)
    print(f"fit eval: {report.passed}/{report.total} passed ({report.rate:.0%})")
    for line in report.failures:
        print("  FAIL", line)
    return 0 if not report.failures else 1


def cmd_demo(args: argparse.Namespace) -> int:
    if args.guardrails:
        run_guardrails()
        return 0
    backend, notice = make_backend(args.live, args.embeddings, args.recording, args.jd)
    if notice:
        print(notice)
    run_demo(args.jd, args.cv, args.stories, backend, threshold=args.threshold, max_steps=args.max_steps)
    return 0


def cmd_metrics(args: argparse.Namespace) -> int:
    eval_report, demo_report = collect(
        args.golden, args.jd, args.cv, args.stories, args.recording, scorer=keyword_scorer
    )
    print(format_metrics(eval_report, demo_report))
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    commands = {
        "score": cmd_score,
        "stories": cmd_stories,
        "add": cmd_add,
        "list": cmd_list,
        "status": cmd_status,
        "summarise": cmd_summarise,
        "extract": cmd_extract,
        "semantic": cmd_semantic,
        "index": cmd_index,
        "match-stories": cmd_match_stories,
        "compare": cmd_compare,
        "agent": cmd_agent,
        "eval": cmd_eval,
        "demo": cmd_demo,
        "metrics": cmd_metrics,
    }
    try:
        return commands[args.command](args)
    except FileNotFoundError as err:
        print(f"Error: file not found: {err.filename}", file=sys.stderr)
    except DataFileError as err:
        print(f"Error: {err}", file=sys.stderr)
    except db.ApplicationNotFound as err:
        print(f"Error: {err}", file=sys.stderr)
    except (LLMError, ExtractionError, AgentError) as err:
        print(f"Error: {err}", file=sys.stderr)
    return 1