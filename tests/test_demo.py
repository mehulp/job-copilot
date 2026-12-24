"""The offline demo, its recording, the guardrails demo and the metrics command."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from copilot import demo
from copilot.cli import main
from copilot.cost import PRICES
from copilot.embeddings import cosine_similarity
from copilot.extract import SYSTEM as EXTRACT_SYSTEM
from copilot.llm import MODEL, Reply
from copilot.offline import (
    NOT_RECORDED,
    Metered,
    OfflineAsk,
    ScriptedAgent,
    estimate_tokens,
    load_recording,
    standin_embed,
)

ROOT = Path(__file__).resolve().parent.parent
JD, CV, STORIES = "data/sample/jd.txt", "data/sample/cv.json", "data/sample/demo_stories.json"
RECORDING = "data/sample/demo_recording.json"


def run(backend, **kwargs):
    lines = []
    report = demo.run_demo(JD, CV, STORIES, backend, out=lines.append, **kwargs)
    return report, "\n".join(lines)


def offline():
    return demo.offline_backend(RECORDING, jd_path=JD)

# --- the offline demo

def test_offline_demo_runs_every_step_from_recorded_answers():
    report, text = run(offline())
    for step in range(1, 7):
        assert f"STEP {step}/6" in text
    assert report.fit_percent == 14
    assert report.requirement_count == 7 and report.coverage is not None
    assert report.agent_steps == 2
    assert [story_id for story_id, _ in report.top_stories] and len(report.top_stories) == 3
    assert report.not_recorded == 0  # every prompt the demo sends has a recorded answer
    assert NOT_RECORDED not in text


def test_offline_demo_is_labelled_and_bills_nothing():
    report, text = run(offline())
    assert "No API key used, nothing billed" in text
    assert "stand-in embedder" in text and "lexical, not semantic" in text
    assert "nothing billed. If run live" in text.splitlines()[-1]
    assert report.live is False


def test_offline_demo_gives_the_same_numbers_every_time():
    first, _ = run(offline())
    second, _ = run(offline())
    assert (first.fit_percent, first.coverage, first.top_stories) == (second.fit_percent, second.coverage, second.top_stories)
    assert first.spend.input_tokens == second.spend.input_tokens


def test_the_agent_answer_passes_the_grounding_check():
    report, text = run(offline())
    assert report.ungrounded == []
    assert "Grounding check: every number in the answer comes from the CV" in text


def test_demo_does_not_fail_when_there_is_no_recorded_answer(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"answers": {}, "agent_final": "{fit_percent}|{missing}|{story_lines}"}))
    report, text = run(demo.offline_backend(str(empty), jd_path=JD))
    assert "Skipped: could not get requirements" in text
    assert report.requirement_count == 0 and report.coverage is None
    assert report.not_recorded >= 1
    assert "STEP 6/6" in text  # the demo still finishes


def test_demo_spend_uses_the_price_list():
    report, _ = run(offline())
    # Estimated tokens priced per model: this must be more than zero while prices are filled in.
    assert report.spend.dollars > 0 and report.spend.input_tokens > report.spend.output_tokens > 0


def test_demo_says_prices_not_set_when_they_are_zero(monkeypatch):
    for model in list(PRICES):
        monkeypatch.setitem(PRICES, model, (0.0, 0.0))
    report, text = run(offline())
    assert "prices not set" in text.splitlines()[-1]


def test_a_live_style_backend_reports_real_usage_not_estimates():
    answers = OfflineAsk(load_recording(RECORDING)["answers"])

    def fake_live_ask(user, system="", max_tokens=0, model=MODEL):
        return Reply(text=answers(user, system=system, model=model).text, input_tokens=100, output_tokens=50)

    backend = demo.Backend(
        name="live model calls", live=True, ask=Metered(fake_live_ask, estimate=False),
        agent_call=ScriptedAgent(JD, load_recording(RECORDING)["agent_final"]),
        embed=standin_embed, embed_label="x", threshold=0.25,
    )
    report, text = run(backend)
    assert report.live and "(real usage)" in text.splitlines()[-1]
    assert [call[1:] for call in backend.ask.calls] == [(100, 50), (100, 50)]

# --- choosing the backend

def test_live_without_a_key_falls_back_to_offline_with_a_notice():
    backend, notice = demo.make_backend(True, None, RECORDING, JD)
    assert backend.live is False and notice == demo.NO_KEY_NOTICE


def test_live_with_a_key_builds_a_live_backend_without_calling_anything(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-placeholder-not-a-real-key")
    backend, notice = demo.make_backend(True, None, RECORDING, JD)
    assert backend.live is True and notice is None
    assert backend.embed_label == demo.LOCAL_LABEL and backend.threshold == demo.LOCAL_THRESHOLD


def test_offline_is_the_default():
    backend, notice = demo.make_backend(False, None, RECORDING, JD)
    assert backend.live is False and notice is None and backend.threshold == demo.STANDIN_THRESHOLD

# --- the recording

def load_generator():
    spec = importlib.util.spec_from_file_location("make_recording", ROOT / "demo" / "make_recording.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_checked_in_recording_matches_what_the_generator_writes():
    """Fails when a prompt, the sample data or the stand-in embedder changed without regenerating."""
    expected = load_generator().build()
    assert load_recording(RECORDING) == expected, "run: python3 demo/make_recording.py"


def test_the_recording_says_it_is_sample_output():
    recording = load_recording(RECORDING)
    assert recording["_note"].startswith("SAMPLE OUTPUT")
    assert "written by hand" in recording["_note"] and "None of it was produced by a model" in recording["_note"]
    requirements = json.loads(next(text for text in recording["answers"].values() if text.startswith("{")))
    assert len(requirements["must_have"]) == 7


def test_the_requirements_prompt_is_keyed_by_the_real_extraction_system_prompt():
    answers = OfflineAsk(load_recording(RECORDING)["answers"])
    assert answers("not a recorded prompt", system=EXTRACT_SYSTEM).text == NOT_RECORDED

# --- the stand-in embedder

def test_standin_embedder_is_deterministic_and_fixed_size():
    first = standin_embed(["Lead engineering teams"])
    assert first == standin_embed(["Lead engineering teams"])
    assert len(first[0]) == len(standin_embed(["x y z"])[0])


def test_standin_embedder_sees_spelling_not_meaning():
    engineer, engineering, kubernetes = standin_embed(["engineer", "engineering", "kubernetes"])
    assert cosine_similarity(engineer, engineering) > 0.5
    assert cosine_similarity(engineer, kubernetes) < 0.1


def test_token_estimate_is_about_four_characters_per_token():
    assert estimate_tokens("a" * 400) == 100
    assert estimate_tokens("") == 1

# --- the guardrails demo

def test_guardrails_demo_shows_all_three_guardrails():
    lines = []
    demo.run_guardrails(out=lines.append)
    text = "\n".join(lines)
    assert "../.env" in text and "BLOCKED" in text and "-> allowed" in text
    assert "[email]" in text and "[phone]" in text and "alex.sample@example.com" in text
    assert "FLAGGED, not in the evidence: 40" in text
    assert "every number is grounded" in text


def test_guardrails_demo_does_not_print_the_home_directory():
    lines = []
    demo.run_guardrails(out=lines.append)
    assert str(Path.home()) not in "\n".join(lines)

# --- the commands

def test_demo_command(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "STEP 1/6" in out and "STEP 6/6" in out


def test_demo_guardrails_command(capsys):
    assert main(["demo", "--guardrails"]) == 0
    assert "GUARDRAILS" in capsys.readouterr().out


def test_demo_live_command_without_a_key_runs_offline(capsys):
    assert main(["demo", "--live"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(demo.NO_KEY_NOTICE) and "offline replay" in out


def test_demo_refuses_live_and_offline_together():
    with pytest.raises(SystemExit):
        main(["demo", "--live", "--offline"])


def test_metrics_command(capsys):
    assert main(["metrics"]) == 0
    out = capsys.readouterr().out
    assert "3/4 passed (75%)" in out
    assert "estimated cost if run live: $" in out
    assert "Latency per step" in out and "total" in out
    assert "Not benchmarks" in out


def test_metrics_says_prices_not_set_when_they_are_zero(capsys, monkeypatch):
    for model in list(PRICES):
        monkeypatch.setitem(PRICES, model, (0.0, 0.0))
    assert main(["metrics"]) == 0
    assert "prices not set" in capsys.readouterr().out

# --- the MCP client demo, over real stdio (slow)

@pytest.mark.slow
def test_mcp_client_demo_runs_against_the_sample_server():
    done = subprocess.run([sys.executable, "demo/mcp_client_demo.py"], cwd=ROOT, capture_output=True,
                          text=True, timeout=90)
    assert done.returncode == 0, done.stderr[-500:]
    assert "tools: best_stories, list_cv_bullets, score_fit" in done.stdout
    assert "fit_percent = 14" in done.stdout
    assert "score_fit(../.env): is_error=True" in done.stdout
