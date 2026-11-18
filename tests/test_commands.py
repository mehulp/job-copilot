"""Every command-line command, with the model and the embedding model replaced by fakes.

These test the plumbing of each command: arguments in, output out. They use temporary files and sample
data, never the private database or CV.
"""
import json

import pytest

from copilot import cli, compare, embeddings
from copilot.agent import AgentResult
from copilot.cli import main
from copilot.llm import Reply
from copilot.offline import standin_embed
from copilot.storage import load_json
from copilot.vectorstore import build_index, retrieve

REQUIREMENTS = {"must_have": ["Experience leading teams on AWS", "A track record of improving release quality"]}


@pytest.fixture
def requirements_path(tmp_path):
    path = tmp_path / "requirements.json"
    path.write_text(json.dumps(REQUIREMENTS))
    return str(path)

# --- the application tracker, on a temporary database

def test_add_list_and_status_use_the_database(monkeypatch, tmp_path, capsys, sample_jd_path):
    monkeypatch.setattr(cli, "DB_PATH", str(tmp_path / "test.db"))
    assert main(["list"]) == 0
    assert "No applications yet." in capsys.readouterr().out

    assert main(["add", "--company", "Example Co", "--title", "Engineering Manager", "--jd", sample_jd_path]) == 0
    assert "Saved application 1: Example Co, Engineering Manager" in capsys.readouterr().out

    assert main(["status", "1", "applied"]) == 0
    assert "Application 1 is now 'applied'." in capsys.readouterr().out

    assert main(["list", "--status", "applied"]) == 0
    assert "Example Co" in capsys.readouterr().out


def test_status_for_an_unknown_application_is_reported(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "DB_PATH", str(tmp_path / "test.db"))
    assert main(["status", "99", "applied"]) == 1
    assert "No application with number 99" in capsys.readouterr().err

# --- commands that call the model

def test_summarise_prints_the_reply_and_tokens(monkeypatch, capsys, sample_jd_path):
    monkeypatch.setattr(cli, "summarise_jd", lambda text: Reply("five short lines", 120, 30))
    assert main(["summarise", "--jd", sample_jd_path]) == 0
    out = capsys.readouterr().out
    assert "five short lines" in out and "(tokens: 120 in, 30 out)" in out


def test_extract_prints_or_saves_the_requirements(monkeypatch, capsys, tmp_path, sample_jd_path):
    monkeypatch.setattr(cli, "extract_requirements", lambda text: REQUIREMENTS)
    assert main(["extract", "--jd", sample_jd_path]) == 0
    assert json.loads(capsys.readouterr().out) == REQUIREMENTS

    out_file = tmp_path / "saved.json"
    assert main(["extract", "--jd", sample_jd_path, "--out", str(out_file)]) == 0
    assert load_json(str(out_file)) == REQUIREMENTS


def test_compare_runs_the_same_task_on_each_model(monkeypatch, capsys, sample_jd_path):
    def fake_ask(prompt, system="", max_tokens=0, model=""):
        return Reply(f"answer from {model}", 100, 40)

    monkeypatch.setattr(
        cli, "compare_models",
        lambda prompt, models, system="", max_tokens=0: compare.compare_models(
            prompt, models, system=system, max_tokens=max_tokens, ask_fn=fake_ask),
    )
    assert main(["compare", "--jd", sample_jd_path, "--models", "small", "big"]) == 0
    out = capsys.readouterr().out
    assert "answer from small" in out and "answer from big" in out


def test_agent_prints_the_answer_and_the_step_count(monkeypatch, capsys, sample_jd_path):
    seen = {}

    def fake_run_agent(goal, registry, tools, max_steps):
        seen.update(goal=goal, max_steps=max_steps, tools=sorted(registry))
        return AgentResult(text="the final answer", steps=2, input_tokens=50, output_tokens=20)

    monkeypatch.setattr(cli, "run_agent", fake_run_agent)
    assert main(["agent", "--jd", sample_jd_path, "--max-steps", "4"]) == 0
    out = capsys.readouterr().out
    assert "the final answer" in out and "(2 steps, tokens: 50 in, 20 out)" in out
    assert sample_jd_path in seen["goal"] and seen["max_steps"] == 4
    assert seen["tools"] == ["best_stories", "list_cv_bullets", "score_fit"]

# --- commands that use the local embedding model (replaced by the stand-in)

def test_semantic_reports_each_requirement_and_the_coverage(monkeypatch, capsys, requirements_path, sample_cv_path):
    monkeypatch.setattr(cli, "best_matches", lambda r, e: embeddings.best_matches(r, e, embed=standin_embed))
    assert main(["semantic", "--requirements", requirements_path, "--cv", sample_cv_path, "--threshold", "0.2"]) == 0
    out = capsys.readouterr().out
    assert "Experience leading teams on AWS" in out and "best match:" in out
    assert "Covered at 0.2:" in out


def test_index_then_match_stories(monkeypatch, capsys, tmp_path, requirements_path, sample_stories_path):
    monkeypatch.setattr(cli, "build_index", lambda stories: build_index(stories, embed=standin_embed))
    monkeypatch.setattr(cli, "retrieve", lambda q, index, k: retrieve(q, index, k=k, embed=standin_embed))
    index_path = str(tmp_path / "index.json")

    assert main(["index", "--stories", sample_stories_path, "--out", index_path]) == 0
    assert f"Indexed 1 stories into {index_path}" in capsys.readouterr().out

    assert main(["match-stories", "--requirements", requirements_path, "--index", index_path, "--top", "1"]) == 0
    assert "[sample-release-turnaround]" in capsys.readouterr().out


def test_match_stories_can_explain_with_the_model(monkeypatch, capsys, tmp_path, requirements_path, sample_stories_path):
    index = build_index(load_json(sample_stories_path), embed=standin_embed)
    index_path = tmp_path / "index.json"
    index_path.write_text(json.dumps(index))
    monkeypatch.setattr(cli, "retrieve", lambda q, idx, k: retrieve(q, idx, k=k, embed=standin_embed))
    monkeypatch.setattr(cli, "suggest", lambda requirements, hits: Reply("use the release story", 200, 30))

    assert main(["match-stories", "--requirements", requirements_path, "--index", str(index_path), "--explain"]) == 0
    out = capsys.readouterr().out
    assert "use the release story" in out and "(tokens: 200 in, 30 out)" in out
