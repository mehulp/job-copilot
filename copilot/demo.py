"""A one-command demo of the whole copilot on sample data.

Offline by default: model answers come from a recorded file, replayed through CachedAsk, so it needs
no API key and cannot fail for network reasons. With --live it calls the real model (key required).
"""
import json
import os
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from textwrap import shorten
from unittest.mock import patch

from copilot import tools
from copilot.agent import run_agent
from copilot.cost import PRICES, Spend, pick_model
from copilot.cvdata import cv_evidence, cv_to_text
from copilot.embeddings import best_matches, coverage, embed_texts
from copilot.evals import redact_contact, ungrounded_numbers
from copilot.extract import ExtractionError, extract_requirements
from copilot.keywords import extract_keywords
from copilot.llm import Reply, ask, call_model
from copilot.offline import (
    STANDIN_LABEL,
    Metered,
    OfflineAsk,
    ScriptedAgent,
    load_recording,
    standin_embed,
)
from copilot.rag import suggest
from copilot.scoring import fit_score
from copilot.storage import load_json
from copilot.textio import load_text
from copilot.tools import TOOLS, data_file
from copilot.vectorstore import build_index, retrieve

STANDIN_THRESHOLD = 0.25  # the stand-in scores run lower than the real model's
LOCAL_THRESHOLD = 0.60

AGENT_GOAL = (
    "Prepare me for the job described in {jd}. Check how well my CV fits, "
    "find my best stories, and list my CV bullets. Then give me: (1) the fit and "
    "the biggest gaps, (2) the three stories to prepare, (3) up to three CV bullets "
    "reworded for this job, using only facts that are already in the bullets, and "
    "(4) a four-line outreach message to a recruiter."
)


@dataclass
class Backend:
    """Where the demo gets model answers, agent turns and embeddings."""

    name: str
    live: bool
    ask: Metered
    agent_call: object
    embed: object
    embed_label: str
    threshold: float
    offline_answers: OfflineAsk | None = None


def offline_backend(recording_path: str, embed=standin_embed, embed_label: str = STANDIN_LABEL,
                    threshold: float = STANDIN_THRESHOLD, jd_path: str = "") -> Backend:
    """Replay recorded answers. No API key, no network."""
    recording = load_recording(recording_path)
    answers = OfflineAsk(recording["answers"])
    return Backend(
        name="offline replay of recorded sample answers",
        live=False,
        ask=Metered(answers, estimate=True),
        agent_call=ScriptedAgent(jd_path, recording["agent_final"]),
        embed=embed,
        embed_label=embed_label,
        threshold=threshold,
        offline_answers=answers,
    )


def live_backend(embed=embed_texts, embed_label: str = "local embedding model (BAAI/bge-small-en-v1.5)",
                 threshold: float = LOCAL_THRESHOLD) -> Backend | None:
    """Call the real model. Returns None when there is no API key."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None

    def agent_call(messages, **kwargs):
        return call_model(messages, model=pick_model("agent"), **kwargs)

    return Backend(
        name="live model calls",
        live=True,
        ask=Metered(ask, estimate=False),
        agent_call=agent_call,
        embed=embed,
        embed_label=embed_label,
        threshold=threshold,
    )


LOCAL_LABEL = "local embedding model (BAAI/bge-small-en-v1.5)"
EMBEDDERS = {
    "standin": (standin_embed, STANDIN_LABEL, STANDIN_THRESHOLD),
    "local": (embed_texts, LOCAL_LABEL, LOCAL_THRESHOLD),
}
NO_KEY_NOTICE = "No ANTHROPIC_API_KEY found, so --live cannot run. Running the offline replay instead."


def make_backend(live: bool, embeddings: str | None, recording_path: str, jd_path: str) -> tuple[Backend, str | None]:
    """Choose the backend. Returns it with a notice to show when --live had to fall back to offline."""
    if live:
        embed, label, threshold = EMBEDDERS[embeddings or "local"]
        backend = live_backend(embed, label, threshold)
        if backend:
            return backend, None
    embed, label, threshold = EMBEDDERS[embeddings or "standin"]
    return offline_backend(recording_path, embed, label, threshold, jd_path), (NO_KEY_NOTICE if live else None)


@dataclass
class DemoReport:
    mode: str
    embed_label: str
    live: bool
    fit_percent: int = 0
    jd_keywords: int = 0
    matched: int = 0
    requirement_count: int = 0
    coverage: float | None = None
    threshold: float = 0.0
    top_stories: list = field(default_factory=list)
    agent_steps: int = 0
    ungrounded: list = field(default_factory=list)
    spend: Spend = field(default_factory=Spend)
    models_used: list = field(default_factory=list)
    step_seconds: dict = field(default_factory=dict)
    total_seconds: float = 0.0
    not_recorded: int = 0


@contextmanager
def timed(report: DemoReport, name: str):
    start = time.perf_counter()
    yield
    report.step_seconds[name] = time.perf_counter() - start


def header(out, number: int, title: str) -> None:
    out(f"\nSTEP {number}/6  {title}")
    out("-" * 72)


def demo_registry(cv_path: str, index: list[dict], embed) -> dict:
    """The agent's three tools, pointed at sample data and the given embedder."""

    def score_fit(jd_path: str) -> dict:
        with patch.object(tools, "CV_PATH", cv_path):
            return tools.score_fit_tool(jd_path)

    def best_stories(jd_path: str, top: int = 3) -> list[dict]:
        hits = retrieve(load_text(data_file(jd_path)), index, k=top, embed=embed)
        return [{"id": hit.id, "title": hit.title, "score": round(hit.score, 2)} for hit in hits]

    def list_cv_bullets() -> list[str]:
        return cv_evidence(load_json(cv_path))

    return {"score_fit": score_fit, "best_stories": best_stories, "list_cv_bullets": list_cv_bullets}


def run_demo(jd_path: str, cv_path: str, stories_path: str, backend: Backend,
             threshold: float | None = None, max_steps: int = 6, out=print) -> DemoReport:
    """Run the six steps and print them. Returns the numbers for the metrics command."""
    report = DemoReport(mode=backend.name, embed_label=backend.embed_label, live=backend.live)
    report.threshold = threshold if threshold is not None else backend.threshold
    started = time.perf_counter()

    jd_text = load_text(jd_path)
    cv = load_json(cv_path)
    out(f"JOB COPILOT DEMO: {backend.name}")
    if not backend.live:
        out("No API key used, nothing billed. Answers marked (recorded) are hand-written sample output.")
    out(f"Embeddings: {backend.embed_label}")

    # 1. the job description
    header(out, 1, "A job description comes in")
    with timed(report, "1 job description"):
        title = jd_text.strip().splitlines()[0]
        out(f"  {title}")
        out(f"  {len(jd_text):,} characters, {len(jd_text.split())} words. CV: {cv.get('name', 'unknown')} (sample data)")

    # 2. keyword fit
    header(out, 2, "Keyword fit score")
    with timed(report, "2 keyword fit"):
        jd_keywords = extract_keywords(jd_text)
        score, matched, missing = fit_score(jd_keywords, extract_keywords(cv_to_text(cv)))
        report.fit_percent, report.jd_keywords, report.matched = score, len(jd_keywords), len(matched)
        out(f"  Fit {score}%: {len(matched)} of {len(jd_keywords)} job keywords appear in the CV")
        out(f"  Biggest gaps: {', '.join(sorted(missing)[:8])} ...")
        out("  (A crude measure. The next step looks at meaning, not just words.)")

    # 3. semantic fit
    header(out, 3, "Semantic fit: requirements against CV bullets")
    requirements: list[str] = []
    with timed(report, "3 semantic fit"):
        model = pick_model("extract")
        try:
            requirements = extract_requirements(jd_text, ask_fn=_with_model(backend.ask, model))["must_have"]
        except ExtractionError as err:
            out(f"  Skipped: could not get requirements for this job description ({err})")
        report.requirement_count = len(requirements)
        if requirements:
            report.models_used.append(model)
            matches = best_matches(requirements, cv_evidence(cv), embed=backend.embed)
            out(f"  {len(requirements)} must-have requirements ({'live' if backend.live else 'recorded'} extraction)")
            for match in matches:
                out(f"  {match.score:.2f}  {shorten(match.requirement, 66, placeholder='...')}")
                out(f"        best bullet: {shorten(match.evidence, 60, placeholder='...')}")
            report.coverage = coverage(matches, threshold=report.threshold)
            out(f"  Covered at {report.threshold:.2f}: {report.coverage:.0%} of the must-haves")

    # 4. best stories (RAG)
    header(out, 4, "Best matching interview stories (retrieval)")
    stories = load_json(stories_path)
    with timed(report, "4 stories"):
        index = build_index(stories, embed=backend.embed)
        hits = retrieve(jd_text, index, k=3, embed=backend.embed)
        report.top_stories = [(hit.id, round(hit.score, 2)) for hit in hits]
        out(f"  Searched {len(index)} stories, using the whole job description as the query")
        for hit in hits:
            out(f"  {hit.score:.2f}  {hit.title}  [{hit.id}]")
        if requirements:
            model = pick_model("summarise")
            advice = suggest(requirements, hits, ask_fn=_with_model(backend.ask, model))
            report.models_used.append(model)
            out(f"\n  How to use them ({'live' if backend.live else 'recorded'}):")
            for line in advice.text.strip().splitlines():
                out(f"    {line}")

    # 5. the agent
    header(out, 5, "An agent picks tools and drafts the application")
    with timed(report, "5 agent"):
        registry = demo_registry(cv_path, index, backend.embed)
        if isinstance(backend.agent_call, ScriptedAgent):
            backend.agent_call.jd_path = jd_path
        result = run_agent(AGENT_GOAL.format(jd=jd_path), registry, TOOLS, call=backend.agent_call,
                           max_steps=max_steps)
        report.agent_steps = result.steps
        report.spend.add(pick_model("agent"), Reply(result.text, result.input_tokens, result.output_tokens))
        out(f"  {result.steps} model turns, tools run: score_fit, best_stories, list_cv_bullets\n")
        for line in result.text.strip().splitlines():
            out(f"  {line}")
        evidence = " ".join(cv_evidence(cv)) + " " + json.dumps(registry["score_fit"](jd_path))
        report.ungrounded = ungrounded_numbers(result.text, evidence)
        if report.ungrounded:
            out(f"\n  GROUNDING CHECK: numbers not found in the CV or tool results: {', '.join(report.ungrounded)}")
        else:
            out("\n  Grounding check: every number in the answer comes from the CV or a tool result.")

    # 6. spend
    header(out, 6, "Spend")
    for model, tokens_in, tokens_out in backend.ask.calls:
        report.spend.add(model, Reply("", tokens_in, tokens_out))
    report.total_seconds = time.perf_counter() - started
    if backend.offline_answers:
        report.not_recorded = backend.offline_answers.misses
    out("  " + spend_line(report))
    return report


def _with_model(ask_fn: Metered, model: str):
    """The existing functions call ask_fn(prompt, system=..., max_tokens=...). Add the model to use."""

    def call(prompt, system="", max_tokens=0):
        return ask_fn(prompt, system=system, max_tokens=max_tokens, model=model)

    return call


def models_priced(models: list[str]) -> bool:
    """True when every model has a real price in PRICES."""
    return all(PRICES.get(model, (0.0, 0.0)) != (0.0, 0.0) for model in models)


def spend_line(report: DemoReport) -> str:
    spend = report.spend
    models = sorted(set(report.models_used + [pick_model("agent")]))
    cost = f"${spend.dollars:.4f}" if models_priced(models) else "prices not set"
    if report.live:
        return (f"{spend.input_tokens:,} tokens in, {spend.output_tokens:,} out = {cost} (real usage) "
                f"| {report.total_seconds:.1f}s")
    return (f"nothing billed. If run live: about {spend.input_tokens:,} tokens in, {spend.output_tokens:,} out, "
            f"around {cost} (estimated from text size) | {report.total_seconds:.2f}s offline")


def run_guardrails(out=print) -> None:
    """Show the three guardrails working. Nothing here calls a model."""
    out("GUARDRAILS (all offline, no model involved)")

    out("\n1. File access stays inside data/")
    for path in ("../.env", "data/sample/jd.txt"):
        try:
            data_file(path)
            out(f"  agent asks for {path:<20} -> allowed")
        except ValueError as err:
            shown = str(err).replace(os.getcwd(), ".").replace(str(Path.home()), "~")
            out(f"  agent asks for {path:<20} -> BLOCKED: {shown}")

    out("\n2. Contact details are redacted")
    text = "Mail me at alex.sample@example.com or call +91 98765 43210."
    out(f"  before: {text}")
    out(f"  after : {redact_contact(text)}")

    out("\n3. Invented numbers are flagged (grounding check)")
    evidence = "Led 12 engineers. Cut onboarding from 3 weeks to 1."
    out(f"  evidence: {evidence}")
    for claim in ("I led 12 engineers and cut cycle time by 40%.", "I led 12 engineers and cut onboarding to 1 week."):
        flagged = ungrounded_numbers(claim, evidence)
        verdict = f"FLAGGED, not in the evidence: {', '.join(flagged)}" if flagged else "ok, every number is grounded"
        out(f'  "{claim}" -> {verdict}')
    out("  Known limit: the check reads digits only, so \"fifty\" would pass.")
